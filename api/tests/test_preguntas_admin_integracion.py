"""Opcional: el banco de preguntas y su siembra contra un Postgres LOCAL con pgvector (HAC-24).

Se salta si no hay PRUEBA_DATABASE_URL (en la CI no la hay). Con el docker-compose del repo:

    PRUEBA_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres \
        .venv/bin/pytest tests/test_preguntas_admin_integracion.py

Crea una base temporal, corre las migraciones (0005 trae `preguntas` y `documentos`), siembra el banco con
`scripts/cargar_preguntas.py` y la borra al final. Solo se reemplaza `usuario_actual`: la sesión, las consultas
y las reglas de la tabla son las de verdad. Solo acepta servidores locales, nunca Supabase.
"""

import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import NullPool
from test_preguntas_admin import MARTA, NUEVA, RUTA, error, ok

from app.auth import usuario_actual
from app.config import Config, config
from app.db import sesion
from app.main import app
from app.routers import preguntas_admin
from scripts import cargar_preguntas

URL = os.environ.get("PRUEBA_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not URL, reason="sin PRUEBA_DATABASE_URL (Postgres local con pgvector)")

API = Path(__file__).resolve().parents[1]


def _alembic(*args: str) -> None:
    r = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", str(API / "alembic.ini"), *args],
        cwd=API, capture_output=True, text=True, timeout=120,
    )
    assert r.returncode == 0, r.stderr


def _limpiar_caches() -> None:
    config.cache_clear()
    sesion.motor.cache_clear()
    sesion.fabrica.cache_clear()


@pytest.fixture
def base(monkeypatch, tmp_path) -> Engine:
    url = make_url(Config(database_url=URL).url_base)
    host = url.host or str(url.query.get("host", ""))
    assert host in ("localhost", "127.0.0.1", "::1") or host.startswith("/"), "PRUEBA_DATABASE_URL debe ser local"
    nombre = f"cuidadores_preguntas_{uuid.uuid4().hex[:8]}"
    servidor = create_engine(url, isolation_level="AUTOCOMMIT", poolclass=NullPool)
    with servidor.connect() as c:
        c.execute(text(f'create database "{nombre}"'))
    url_prueba = url.set(database=nombre)
    monkeypatch.setenv("DATABASE_URL", url_prueba.render_as_string(hide_password=False))
    # Solo los cursos de ejemplo: lo que haya en contenido/preguntas/ no cambia las cuentas de estas pruebas.
    monkeypatch.setattr(cargar_preguntas, "CONTENIDO_PREGUNTAS", tmp_path / "sin-contenido")
    _limpiar_caches()
    motor = create_engine(url_prueba, poolclass=NullPool)
    try:
        _alembic("upgrade", "head")
        with motor.begin() as c:
            c.execute(
                text("insert into perfiles (id, correo, nombre, rol, proveedor) values (:id, :correo, :nombre, :rol, :proveedor)"),
                MARTA.model_dump(include={"id", "correo", "nombre", "rol", "proveedor"}),
            )
        yield motor
    finally:
        motor.dispose()
        _limpiar_caches()
        with servidor.connect() as c:
            c.execute(text(f'drop database "{nombre}" with (force)'))


@pytest.fixture
def cliente(base) -> TestClient:
    app.dependency_overrides[usuario_actual] = lambda: MARTA
    yield TestClient(app)
    app.dependency_overrides.clear()


def _filas(motor: Engine, sql: str, **parametros) -> list[tuple]:
    with motor.connect() as c:
        return [tuple(f) for f in c.execute(text(sql), parametros).all()]


def test_siembra_idempotente_con_los_borradores_de_ejemplo(base):
    assert cargar_preguntas.main(["--borradores-de-ejemplo"]) == 0
    resumen = "select estado, origen, cita_verificada, count(*) from preguntas group by 1, 2, 3 order by 1, 2, 3"
    assert _filas(base, resumen) == [("aprobada", "semilla", True, 25), ("borrador", "ia", False, 1), ("borrador", "ia", True, 2)]
    assert _filas(base, "select habilidad_id, count(*) from preguntas where origen = 'semilla' group by 1 order by 1") == [
        ("empatia", 5), ("gestion_peticiones", 5), ("lenguaje_claro", 5), ("manejo_conflicto", 10),
    ]
    fechas = _filas(base, "select id, actualizada from preguntas order by id")
    assert cargar_preguntas.main([]) == 0
    assert cargar_preguntas.main(["--borradores-de-ejemplo"]) == 0
    assert _filas(base, "select id, actualizada from preguntas order by id") == fechas  # nada cambió
    assert _filas(base, "select count(*) from documentos") == [(1,)]


def test_carga_los_archivos_reales_de_contenido(base):
    carpeta = cargar_preguntas.RAIZ / "contenido" / "preguntas"
    if not carpeta.is_dir():
        pytest.skip("todavía no hay contenido/preguntas/")
    assert cargar_preguntas.main(["--carpeta", str(carpeta)]) == 0
    assert _filas(base, "select count(*), count(imagen), count(*) filter (where cita_verificada) from preguntas") == [(73, 8, 73)]
    fechas = _filas(base, "select id, actualizada from preguntas order by id")
    assert cargar_preguntas.main(["--carpeta", str(carpeta)]) == 0
    assert _filas(base, "select id, actualizada from preguntas order by id") == fechas


def test_banco_con_la_base_de_verdad(cliente, base):
    assert cargar_preguntas.main(["--borradores-de-ejemplo"]) == 0
    lista = ok(cliente.get(RUTA), schema="lista_preguntas_admin")
    assert lista["conteo"] == {"todas": 28, "borrador": 3, "aprobada": 25, "descartada": 0}
    assert [p["id"] for p in lista["preguntas"][:3]] == ["ejemplo-borrador-1", "ejemplo-borrador-2", "ejemplo-borrador-3"]
    por_id = {p["id"]: p for p in lista["preguntas"]}
    assert por_id["respuestas-p1"]["fuentes"][0]["detalle"]["tipo_original"] == "reporte_peticiones"
    assert [p["id"] for p in ok(cliente.get(RUTA, params={"q": "LE GRITA", "origen": "semilla"}), schema="lista_preguntas_admin")["preguntas"]] == [
        "alterado-p1"
    ]

    # Aprobar con la cita verificada; sin ella, VALIDACION.
    aprobada = ok(cliente.patch(f"{RUTA}/ejemplo-borrador-1", json={"estado": "aprobada"}))
    assert aprobada["estado"] == "aprobada" and aprobada["actualizada"] > por_id["ejemplo-borrador-1"]["actualizada"]
    e = error(cliente.patch(f"{RUTA}/ejemplo-borrador-3", json={"estado": "aprobada"}), 422, "VALIDACION")
    assert e["mensaje"] == preguntas_admin.SIN_CITA
    assert _filas(base, "select estado, revisada_por from preguntas where id = 'ejemplo-borrador-1'") == [("aprobada", MARTA.id)]

    # Corregir la cita con el texto que sí está en la circular, y aprobar.
    fuente = {**por_id["ejemplo-borrador-3"]["fuentes"][0], "texto": "jornada continua de lunes a viernes"}
    assert ok(cliente.patch(f"{RUTA}/ejemplo-borrador-3", json={"fuentes": [fuente]}))["cita_verificada"] is False
    fuente["texto"] = "Fuera de ese horario, las peticiones se pueden radicar por el canal virtual."
    corregida = ok(cliente.patch(f"{RUTA}/ejemplo-borrador-3", json={"fuentes": [fuente], "estado": "aprobada"}))
    assert (corregida["estado"], corregida["cita_verificada"]) == ("aprobada", True)

    # Crear a mano, con fecha de la base y con imagen; quitarla deja NULL de SQL (preguntas_imagen_check).
    imagen = {"url": "/preguntas/ventanilla.webp", "alt": "Una ventanilla de atención (dato de ejemplo)."}
    creada = ok(cliente.post(RUTA, json={**NUEVA, "imagen": imagen}), 201)
    assert creada["imagen"] == imagen
    assert _filas(base, "select origen, creada_por, imagen from preguntas where id = :id", id=creada["id"]) == [
        ("manual", MARTA.id, imagen)
    ]
    assert ok(cliente.patch(f"{RUTA}/{creada['id']}", json={"imagen": None}))["imagen"] is None
    assert _filas(base, "select imagen is null from preguntas where id = :id", id=creada["id"]) == [(True,)]


def test_la_base_no_deja_aprobar_sin_cita(base):
    assert cargar_preguntas.main(["--borradores-de-ejemplo"]) == 0
    with pytest.raises(IntegrityError, match="preguntas_aprobada_con_cita_check"), base.begin() as c:
        c.execute(text("update preguntas set estado = 'aprobada' where id = 'ejemplo-borrador-3'"))
    with pytest.raises(IntegrityError, match="preguntas_correcta_check"), base.begin() as c:
        c.execute(text("update preguntas set correcta = 4 where id = 'alterado-p1'"))


def test_si_la_base_rechaza_el_cambio_la_api_responde_validacion(cliente, base, monkeypatch):
    assert cargar_preguntas.main([]) == 0
    monkeypatch.setattr(preguntas_admin, "revisar_opciones", lambda *_: None)
    e = error(cliente.patch(f"{RUTA}/alterado-p1", json={"tipo": "verdadero_falso"}), 422, "VALIDACION")
    assert e["mensaje"] == preguntas_admin.NO_CUMPLE
    assert _filas(base, "select tipo from preguntas where id = 'alterado-p1'") == [("opcion_multiple",)]

"""Opcional: las rutas de práctica con las consultas reales contra un Postgres LOCAL con pgvector.

Se salta si no hay PRUEBA_DATABASE_URL (en la CI no la hay). Con el docker-compose del repo:

    PRUEBA_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres \
        .venv/bin/pytest tests/test_practica_integracion.py

Crea una base temporal, corre las migraciones, carga contenido/ (casos y rúbrica) y la borra al final.
Solo se reemplazan `usuario_actual` y la fecha de hoy; el repositorio y la sesión son los de verdad.
"""

import json
import os
import subprocess
import sys
import uuid
from datetime import timedelta
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool
from test_practica import (
    ADMIN,
    ANTEAYER,
    AUTOEVALUACION,
    HOY,
    OTRO,
    SIN_SERVIDOR,
    USUARIO,
    Contexto,
    error,
    ok,
)

from app.auth import usuario_actual
from app.config import Config, config
from app.db import sesion
from app.main import app
from app.routers.practica import fecha_de_hoy
from scripts import cargar_contenido

URL = os.environ.get("PRUEBA_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not URL, reason="sin PRUEBA_DATABASE_URL (Postgres local con pgvector)")

API = Path(__file__).resolve().parents[1]
CONTENIDO = API.parent / "contenido"
SERVIDOR_USUARIO, SERVIDOR_OTRO = uuid.uuid4(), uuid.uuid4()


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
def base(monkeypatch) -> Engine:
    url = make_url(Config(database_url=URL).url_base)
    host = url.host or str(url.query.get("host", ""))
    assert host in ("localhost", "127.0.0.1", "::1") or host.startswith("/"), "PRUEBA_DATABASE_URL debe ser local"
    nombre = f"cuidadores_practica_{uuid.uuid4().hex[:8]}"
    servidor = create_engine(url, isolation_level="AUTOCOMMIT", poolclass=NullPool)
    with servidor.connect() as c:
        c.execute(text(f'create database "{nombre}"'))
    url_prueba = url.set(database=nombre)
    monkeypatch.setenv("DATABASE_URL", url_prueba.render_as_string(hide_password=False))
    _limpiar_caches()
    motor = create_engine(url_prueba, poolclass=NullPool)
    try:
        _alembic("upgrade", "head")
        assert cargar_contenido.main([]) == 0
        with motor.begin() as c:
            for servidor_id, alias in ((SERVIDOR_USUARIO, "Laura"), (SERVIDOR_OTRO, "Pedro")):
                c.execute(text("insert into servidores (id, alias) values (:id, :alias)"),
                          {"id": servidor_id, "alias": alias})
                c.execute(text("insert into juego (servidor_id) values (:id)"), {"id": servidor_id})
            for perfil, servidor_id in ((USUARIO, SERVIDOR_USUARIO), (OTRO, SERVIDOR_OTRO), (SIN_SERVIDOR, None),
                                        (ADMIN, None)):
                c.execute(
                    text("insert into perfiles (id, correo, nombre, rol, proveedor, servidor_id)"
                         " values (:id, :correo, :nombre, :rol, :proveedor, :servidor_id)"),
                    perfil.model_dump(include={"id", "correo", "nombre", "rol", "proveedor"})
                    | {"servidor_id": servidor_id},
                )
        yield motor
    finally:
        motor.dispose()
        _limpiar_caches()
        with servidor.connect() as c:
            c.execute(text(f'drop database "{nombre}" with (force)'))


@pytest.fixture
def ctx() -> Contexto:
    return Contexto()


@pytest.fixture
def cliente(base, ctx) -> TestClient:
    app.dependency_overrides[usuario_actual] = lambda: ctx.perfil
    app.dependency_overrides[fecha_de_hoy] = lambda: ctx.hoy
    yield TestClient(app)
    app.dependency_overrides.clear()


def _filas(motor: Engine, sql: str, **parametros) -> list[tuple]:
    with motor.connect() as c:
        return [tuple(f) for f in c.execute(text(sql), parametros).all()]


def _ids_por_orden() -> list[str]:
    casos = [json.loads(r.read_text(encoding="utf-8")) for r in (CONTENIDO / "casos").glob("*.json")]
    return [c["id"] for c in sorted(casos, key=lambda c: c["orden"])]


def _responder(cliente: TestClient, caso_id: str) -> str:
    cuerpo = ok(cliente.post("/v1/respuestas", json={"caso_id": caso_id, "texto": "Entiendo su molestia."}),
                "respuesta_creada")
    return cuerpo["respuesta_id"]


def _siguiente(cliente: TestClient) -> str:
    cuerpo = ok(cliente.get("/v1/casos/siguiente"), "caso")
    assert "respuesta_modelo" not in cuerpo
    return cuerpo["id"]


def test_orden_fijo_y_luego_el_mas_antiguo(cliente, ctx):
    ids = _ids_por_orden()
    vistos = []
    for _ in ids:
        vistos.append(_siguiente(cliente))
        _responder(cliente, vistos[-1])
    assert vistos == ids
    assert _siguiente(cliente) == ids[0]  # ya respondió todos: el más antiguo
    _responder(cliente, ids[0])
    assert _siguiente(cliente) == ids[1]
    ctx.perfil = OTRO  # las respuestas de otra persona no cuentan
    assert _siguiente(cliente) == ids[0]


def test_respuesta_autoevaluacion_y_racha(cliente, ctx, base):
    caso_id = _ids_por_orden()[0]
    cuerpo = ok(cliente.post("/v1/respuestas", json={"caso_id": caso_id, "texto": "Hola"}), "respuesta_creada")
    assert cuerpo["rubrica"] == json.loads((CONTENIDO / "rubrica.json").read_text(encoding="utf-8"))
    modelo = json.loads((CONTENIDO / "casos" / f"{caso_id}.json").read_text(encoding="utf-8"))["respuesta_modelo"]
    assert cuerpo["respuesta_modelo"] == modelo
    respuesta_id = cuerpo["respuesta_id"]

    estado = ok(cliente.post(f"/v1/respuestas/{respuesta_id}/autoevaluacion", json=AUTOEVALUACION), "estado_juego")
    assert estado["racha"] == 1
    [(guardada,)] = _filas(base, "select autoevaluacion from respuestas where id = :id", id=UUID(respuesta_id))
    assert guardada == AUTOEVALUACION
    assert _filas(base, "select racha, ultima_practica from juego where servidor_id = :s", s=SERVIDOR_USUARIO) == [
        (1, HOY)
    ]

    # Repetida: no cambia nada, ni al día siguiente.
    ctx.hoy = HOY + timedelta(days=1)
    otra = {"empatia": 0, "claridad": 0, "solucion": 0, "plazo": 0}
    assert ok(cliente.post(f"/v1/respuestas/{respuesta_id}/autoevaluacion", json=otra), "estado_juego") == estado
    assert _filas(base, "select autoevaluacion from respuestas where id = :id", id=UUID(respuesta_id)) == [
        (AUTOEVALUACION,)
    ]

    # Día siguiente, caso nuevo: sube a 2.
    nueva = _responder(cliente, _siguiente(cliente))
    assert ok(cliente.post(f"/v1/respuestas/{nueva}/autoevaluacion", json=AUTOEVALUACION), "estado_juego")[
        "racha"] == 2

    # Ajena: 404 y no se toca.
    ctx.perfil = OTRO
    error(cliente.post(f"/v1/respuestas/{nueva}/autoevaluacion", json=AUTOEVALUACION), 404, "NO_ENCONTRADO")
    assert _filas(base, "select racha from juego where servidor_id = :s", s=SERVIDOR_OTRO) == [(0,)]


def test_racha_vencida_se_muestra_en_0_sin_escribir(cliente, base):
    with base.begin() as c:
        c.execute(text("update juego set racha = 7, ultima_practica = :d, xp_total = 30 where servidor_id = :s"),
                  {"d": ANTEAYER, "s": SERVIDOR_USUARIO})
    estado = ok(cliente.get("/v1/juego"), "estado_juego")
    assert estado == {"racha": 0, "xp_total": 30, "xp_semana": 0, "meta_diaria": 100, "xp_hoy": 0, "liga": "bronce"}
    assert ok(cliente.get("/v1/yo"), "yo")["juego"] == estado
    assert _filas(base, "select racha, ultima_practica from juego where servidor_id = :s", s=SERVIDOR_USUARIO) == [
        (7, ANTEAYER)
    ]


def test_usuario_sin_servidor_lo_crea_al_responder(cliente, ctx, base):
    ctx.perfil = SIN_SERVIDOR
    assert ok(cliente.get("/v1/yo"), "yo")["juego"]["racha"] == 0
    respuesta_id = _responder(cliente, _siguiente(cliente))
    [(servidor_id, alias, racha)] = _filas(
        base,
        "select s.id, s.alias, j.racha from perfiles p join servidores s on s.id = p.servidor_id"
        " join juego j on j.servidor_id = s.id where p.id = :id",
        id=SIN_SERVIDOR.id,
    )
    assert (alias, racha) == ("Ana", 0)
    estado = ok(cliente.post(f"/v1/respuestas/{respuesta_id}/autoevaluacion", json=AUTOEVALUACION), "estado_juego")
    assert estado["racha"] == 1


def test_errores(cliente, ctx, base):
    error(cliente.post("/v1/respuestas", json={"caso_id": "caso-no-existe", "texto": "Hola"}), 404, "NO_ENCONTRADO")
    error(cliente.post(f"/v1/respuestas/{uuid.uuid4()}/autoevaluacion", json=AUTOEVALUACION), 404, "NO_ENCONTRADO")
    with base.begin() as c:
        c.execute(text("delete from rubricas"))
    error(cliente.post("/v1/respuestas", json={"caso_id": _ids_por_orden()[0], "texto": "Hola"}), 404,
          "NO_ENCONTRADO")
    assert _filas(base, "select count(*) from respuestas") == [(0,)]
    ctx.perfil = ADMIN
    assert ok(cliente.get("/v1/yo"), "yo")["juego"] is None
    error(cliente.get("/v1/casos/siguiente"), 403, "SIN_PERMISO")
    with base.begin() as c:
        c.execute(text("delete from casos"))
    ctx.perfil = USUARIO
    error(cliente.get("/v1/casos/siguiente"), 404, "NO_ENCONTRADO")


def test_rubrica_cargada_y_recargada(base, tmp_path):
    [(criterios, primero)] = _filas(base, "select criterios, actualizado from rubricas where id = 'principal'")
    assert criterios == json.loads((CONTENIDO / "rubrica.json").read_text(encoding="utf-8"))["criterios"]
    rubrica = {"criterios": [c | {"nombre": c["nombre"] + " (v2)"} for c in criterios]}
    (tmp_path / "rubrica.json").write_text(json.dumps(rubrica), encoding="utf-8")
    assert cargar_contenido.main(["--rubrica", str(tmp_path / "rubrica.json")]) == 0
    [(nombres, segundo)] = _filas(
        base, "select criterios->0->>'nombre', actualizado from rubricas where id = 'principal'"
    )
    assert nombres == "Empatía (v2)" and segundo > primero
    assert _filas(base, "select relrowsecurity from pg_class where relname = 'rubricas'") == [(True,)]

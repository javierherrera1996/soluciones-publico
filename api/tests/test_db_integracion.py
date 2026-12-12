"""Opcional: migraciones, disparador y cargador contra un Postgres LOCAL con pgvector.

Se salta si no hay PRUEBA_DATABASE_URL (en la CI no la hay). Con el docker-compose del repo:

    PRUEBA_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres .venv/bin/pytest tests/test_db_integracion.py

Cada prueba crea una base temporal y la borra al final. Solo acepta servidores locales, nunca Supabase.
El esquema `auth` de Supabase se simula con una tabla `auth.users` mínima.
"""

import json
import os
import shutil
import subprocess
import sys
import uuid
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool

from app.config import Config, config
from app.db import sesion
from app.db.modelos import TABLAS, TABLAS_SPRINT_3, Base
from scripts import cargar_contenido

URL = os.environ.get("PRUEBA_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not URL, reason="sin PRUEBA_DATABASE_URL (Postgres local con pgvector)")

API = Path(__file__).resolve().parents[1]
EJEMPLO = API.parent / "contratos" / "ejemplos" / "caso_contenido.json"


@pytest.fixture
def base(monkeypatch) -> Engine:
    url = make_url(Config(database_url=URL).url_base)
    host = url.host or str(url.query.get("host", ""))
    assert host in ("localhost", "127.0.0.1", "::1") or host.startswith("/"), "PRUEBA_DATABASE_URL debe ser local"
    nombre = f"cuidadores_prueba_{uuid.uuid4().hex[:8]}"
    servidor = create_engine(url, isolation_level="AUTOCOMMIT", poolclass=NullPool)
    with servidor.connect() as c:
        c.execute(text(f'create database "{nombre}"'))
    url_prueba = url.set(database=nombre)
    monkeypatch.setenv("DATABASE_URL", url_prueba.render_as_string(hide_password=False))
    config.cache_clear()
    sesion.motor.cache_clear()
    motor = create_engine(url_prueba, poolclass=NullPool)
    try:
        yield motor
    finally:
        config.cache_clear()
        sesion.motor.cache_clear()
        with servidor.connect() as c:
            c.execute(text(f'drop database "{nombre}" with (force)'))


def _alembic(*args: str) -> None:
    r = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", str(API / "alembic.ini"), *args],
        cwd=API, capture_output=True, text=True, timeout=120,
    )
    assert r.returncode == 0, r.stderr


def _filas(motor: Engine, sql: str) -> list:
    with motor.connect() as c:
        return [tuple(f) for f in c.execute(text(sql)).all()]


def _tablas(motor: Engine) -> dict[str, bool]:
    sql = "select relname, relrowsecurity from pg_class where relnamespace = 'public'::regnamespace and relkind = 'r'"
    return dict(_filas(motor, sql))


def test_sin_auth_ida_y_vuelta_con_semilla_y_cargador(base, tmp_path):
    _alembic("upgrade", "head")
    assert _tablas(base) == {t: True for t in (*TABLAS, "alembic_version")}
    assert _filas(base, "select count(*) from entidades") == [(5,)]
    assert _filas(base, "select id from habilidades order by id") == [
        ("empatia",), ("gestion_peticiones",), ("lenguaje_claro",), ("manejo_conflicto",)
    ]
    assert _filas(base, "select count(*) from pg_proc where proname = 'crear_perfil'") == [(0,)]

    shutil.copy(EJEMPLO, tmp_path / "caso.json")
    assert cargar_contenido.main(["--dir", str(tmp_path)]) == 0
    caso = json.loads(EJEMPLO.read_text(encoding="utf-8")) | {"titulo": "Título nuevo"}
    (tmp_path / "caso.json").write_text(json.dumps(caso), encoding="utf-8")
    assert cargar_contenido.main(["--dir", str(tmp_path)]) == 0
    assert _filas(base, "select id, titulo, canal, orden, perfil->>'animo' from casos") == [
        ("caso-ventanilla-prisa", "Título nuevo", "ventanilla", 1, "molesto")
    ]

    _alembic("downgrade", "base")
    assert set(_tablas(base)) == {"alembic_version"}


def test_disparador_con_auth_simulado(base):
    with base.begin() as c:
        c.execute(text("create schema auth"))
        c.execute(text(
            "create table auth.users (id uuid primary key default gen_random_uuid(), email text,"
            " raw_user_meta_data jsonb, raw_app_meta_data jsonb)"
        ))
    _alembic("upgrade", "head")
    usuarios = [
        ("laura.gomez@ejemplo.test", {"full_name": "Laura Gómez", "name": "Laura Gómez"}, "google"),
        ("pedro.ruiz@ejemplo.test", {"name": "Pedro Ruiz"}, "azure"),
        ("demo.usuario@ejemplo.test", {}, "email"),  # cuenta demo con correo y clave
        ("admin.uno@ejemplo.test", {"full_name": "Ana Admin"}, "google"),
    ]
    with base.begin() as c:
        c.execute(text("insert into admins_iniciales (correo) values ('Admin.Uno@ejemplo.test')"))
        for correo, meta, proveedor in usuarios:
            c.execute(
                text("insert into auth.users (email, raw_user_meta_data, raw_app_meta_data)"
                     " values (:correo, cast(:meta as jsonb), cast(:app as jsonb))"),
                {"correo": correo, "meta": json.dumps(meta), "app": json.dumps({"provider": proveedor})},
            )
    assert _filas(base, """
        select p.correo, p.nombre, p.rol, p.proveedor, p.es_demo, s.alias, j.racha
        from perfiles p left join servidores s on s.id = p.servidor_id left join juego j on j.servidor_id = s.id
        order by p.correo""") == [
        ("admin.uno@ejemplo.test", "Ana Admin", "admin", "google", False, None, None),
        ("demo.usuario@ejemplo.test", None, "usuario", "email", False, "Servidor", 0),
        ("laura.gomez@ejemplo.test", "Laura Gómez", "usuario", "google", False, "Laura", 0),
        ("pedro.ruiz@ejemplo.test", "Pedro Ruiz", "usuario", "azure", False, "Pedro", 0),
    ]
    with base.begin() as c:
        c.execute(text("delete from auth.users where email = 'pedro.ruiz@ejemplo.test'"))
    assert _filas(base, "select count(*) from perfiles") == [(3,)]

    _alembic("downgrade", "base")
    assert _filas(base, "select count(*) from pg_trigger where tgname = 'al_crear_usuario'") == [(0,)]


def _insertar(motor: Engine, sql: str, **params) -> list:
    with motor.begin() as c:
        r = c.execute(text(sql), params)
        return [tuple(f) for f in r.all()] if r.returns_rows else []


def _rechaza(motor: Engine, sql: str, restriccion: str | tuple[str, ...], **params) -> None:
    """La base rechaza la fila por una de estas restricciones (y no con otro error)."""
    with pytest.raises(IntegrityError) as e:
        _insertar(motor, sql, **params)
    nombres = (restriccion,) if isinstance(restriccion, str) else restriccion
    assert any(f'constraint "{n}"' in str(e.value) for n in nombres), str(e.value)


FUENTE = json.dumps([{"tipo": "manual", "referencia": "Manual V3, capítulo III, página 60", "texto": "“Entiendo su molestia”"}])
NUEVA_PREGUNTA = (
    "insert into preguntas (id, tipo, enunciado, opciones, correcta, explicacion, fuentes, estado, origen, grupo,"
    " cita_verificada) values (:id, :tipo, 'Enunciado de prueba', cast(:opciones as jsonb), :correcta, 'Porque sí.',"
    " cast(:fuentes as jsonb), :estado, 'semilla', 'socioemocional', :cita)"
)
VF = json.dumps(["Verdadero", "Falso"])
CUATRO = json.dumps(["a", "b", "c", "d"])


def _pregunta(**cambios) -> dict:
    return {"id": "p-prueba", "tipo": "verdadero_falso", "opciones": VF, "correcta": 0, "fuentes": FUENTE,
            "estado": "aprobada", "cita": True} | cambios


def test_sprint_3_restricciones_y_borrado_de_perfiles(base):
    _alembic("upgrade", "head")
    # Restricciones e índices de la base, iguales a los de los modelos.
    checks = dict(_filas(base, """
        select conname, conrelid::regclass::text from pg_constraint
        where contype = 'c' and connamespace = 'public'::regnamespace"""))
    en_modelos = {
        r.name for t in Base.metadata.tables.values() for r in t.constraints if r.__class__.__name__ == "CheckConstraint"
    }
    assert set(checks) == en_modelos
    indices = {n for (n,) in _filas(base, "select indexname from pg_indexes where schemaname = 'public'")}
    assert {i.name for t in Base.metadata.tables.values() for i in t.indexes} <= indices

    # Preguntas: tipo y número de opciones, correcta dentro de las opciones, fuentes y aprobación con cita.
    _insertar(base, NUEVA_PREGUNTA, **_pregunta())
    _insertar(base, NUEVA_PREGUNTA, **_pregunta(id="p-om", tipo="opcion_multiple", opciones=CUATRO, correcta=3))
    _insertar(base, NUEVA_PREGUNTA, **_pregunta(id="p-sin-cita", estado="borrador", cita=False))
    _rechaza(base, NUEVA_PREGUNTA, "preguntas_opciones_check", **_pregunta(id="x1", tipo="opcion_multiple", opciones=VF))
    _rechaza(base, NUEVA_PREGUNTA, "preguntas_opciones_check", **_pregunta(id="x2", opciones=CUATRO))
    # Opciones que no son arreglo: falla una restricción, no jsonb_array_length.
    _rechaza(base, NUEVA_PREGUNTA, ("preguntas_opciones_check", "preguntas_correcta_check"),
             **_pregunta(id="x3", opciones='{"a": 1}'))
    _rechaza(base, NUEVA_PREGUNTA, "preguntas_correcta_check", **_pregunta(id="x4", correcta=2))
    _rechaza(base, NUEVA_PREGUNTA, "preguntas_correcta_check", **_pregunta(id="x5", correcta=-1))
    _rechaza(base, NUEVA_PREGUNTA, "preguntas_fuentes_check", **_pregunta(id="x6", fuentes="[]"))
    _rechaza(base, NUEVA_PREGUNTA, "preguntas_aprobada_con_cita_check", **_pregunta(id="x7", cita=False))
    _rechaza(base, "update preguntas set estado = 'aprobada' where id = 'p-sin-cita'", "preguntas_aprobada_con_cita_check")

    # Un perfil con sus datos: lo suyo se borra con él; lo que hizo queda con el autor en null.
    [(perfil,)] = _insertar(base, "insert into perfiles (id, correo) values (gen_random_uuid(), 'ana@ejemplo.test') returning id")
    [(servidor,)] = _insertar(base, "insert into servidores (alias) values ('Ana') returning id")
    [(documento,)] = _insertar(
        base, "insert into documentos (titulo, texto, subido_por) values ('Doc', 'Texto', :p) returning id", p=perfil)
    _insertar(base, "update preguntas set documento_id = :d, creada_por = :p where id = 'p-om'", d=documento, p=perfil)
    _insertar(base, "insert into eventos (perfil_id, tipo) values (:p, 'ingreso')", p=perfil)
    _insertar(base, "insert into preferencias_notificacion (perfil_id, hora_recordatorio) values (:p, 7)", p=perfil)
    _insertar(base, "insert into suscripciones_push (perfil_id, endpoint, p256dh, auth)"
                    " values (:p, 'https://push.ejemplo.test/1', 'k', 'a')", p=perfil)
    for url in ("/inicio", "/", None):
        _insertar(base, "insert into notificaciones (perfil_id, tipo, titulo, cuerpo, url)"
                        " values (:p, 'sistema', 'Hola', 'Cuerpo', :url)", p=perfil, url=url)
    for url in ("//otro.sitio", "/\\otro.sitio", "https://otro.sitio", "inicio"):
        _rechaza(base, "insert into notificaciones (perfil_id, tipo, titulo, cuerpo, url)"
                       " values (:p, 'sistema', 'Hola', 'Cuerpo', :url)", "notificaciones_url_check", p=perfil, url=url)
    _rechaza(base, "insert into preferencias_notificacion (perfil_id, hora_recordatorio) values (gen_random_uuid(), 24)",
             "preferencias_notificacion_hora_recordatorio_check")

    _insertar(base, "insert into dominio (servidor_id, habilidad_id) values (:s, 'empatia')", s=servidor)
    assert _filas(base, "select p_dominio::numeric(3,2), theta, intentos from dominio") == [(Decimal("0.30"), 0.0, 0)]
    _rechaza(base, "insert into dominio (servidor_id, habilidad_id) values (:s, 'empatia')", "dominio_pkey", s=servidor)
    _insertar(base, "insert into respuestas_preguntas (servidor_id, pregunta_id, elegida, correcta)"
                    " values (:s, 'p-prueba', 0, true)", s=servidor)

    _insertar(base, "delete from perfiles where id = :p", p=perfil)
    for tabla in ("notificaciones", "suscripciones_push", "preferencias_notificacion"):
        assert _filas(base, f"select count(*) from {tabla}") == [(0,)], tabla
    assert _filas(base, "select perfil_id from eventos") == [(None,)]
    assert _filas(base, "select subido_por from documentos") == [(None,)]
    assert _filas(base, "select creada_por, documento_id is not null from preguntas where id = 'p-om'") == [(None, True)]
    _insertar(base, "delete from documentos")
    assert _filas(base, "select documento_id from preguntas where id = 'p-om'") == [(None,)]

    _alembic("downgrade", "0004")
    assert set(_tablas(base)).isdisjoint(TABLAS_SPRINT_3)
    _alembic("downgrade", "base")
    assert set(_tablas(base)) == {"alembic_version"}

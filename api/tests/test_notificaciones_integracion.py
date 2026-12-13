"""Opcional: las rutas de notificaciones con las consultas reales contra un Postgres LOCAL con pgvector.

Se salta si no hay PRUEBA_DATABASE_URL (en la CI no la hay). Con el docker-compose del repo:

    PRUEBA_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres \
        .venv/bin/pytest tests/test_notificaciones_integracion.py

Crea una base temporal, corre las migraciones y la borra al final. Se reemplazan `usuario_actual`, el reloj y
el push (sin red); el repositorio y la sesión son los de verdad.
"""

import os
import subprocess
import sys
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool
from test_notificaciones import ADMIN, AHORA, OTRO, SECRETO, USUARIO, Contexto, EnviadorFalso, error, ok

from app.auth import usuario_actual
from app.config import Config, config
from app.db import sesion
from app.esquemas import Perfil
from app.main import app
from app.notificaciones.push import enviador_push
from app.notificaciones.repositorio import LLAVE_DESPACHO, MAX_SUSCRIPCIONES
from app.routers.notificaciones import instante_actual

URL = os.environ.get("PRUEBA_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not URL, reason="sin PRUEBA_DATABASE_URL (Postgres local con pgvector)")

API = Path(__file__).resolve().parents[1]
HOY = date(2026, 12, 12)  # AHORA es el 12-dic a las 7:00 p. m. de Bogotá
AYER = HOY - timedelta(days=1)
SIN_SERVIDOR = Perfil(
    id=uuid.UUID("3b2c4d5e-6f7a-4b8c-9d0e-1f2a3b4c5d6e"), correo="ana.torres@ejemplo.test", nombre="Ana Torres",
    rol="usuario", proveedor="google", es_demo=False, entidad=None,
)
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
    nombre = f"cuidadores_avisos_{uuid.uuid4().hex[:8]}"
    servidor = create_engine(url, isolation_level="AUTOCOMMIT", poolclass=NullPool)
    with servidor.connect() as c:
        c.execute(text(f'create database "{nombre}"'))
    url_prueba = url.set(database=nombre)
    monkeypatch.setenv("DATABASE_URL", url_prueba.render_as_string(hide_password=False))
    monkeypatch.setenv("CRON_SECRETO", SECRETO)
    _limpiar_caches()
    motor = create_engine(url_prueba, poolclass=NullPool)
    try:
        _alembic("upgrade", "head")
        with motor.begin() as c:
            for servidor_id, alias in ((SERVIDOR_USUARIO, "Laura"), (SERVIDOR_OTRO, "Pedro")):
                c.execute(text("insert into servidores (id, alias) values (:id, :alias)"), {"id": servidor_id,
                                                                                           "alias": alias})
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
    app.dependency_overrides[instante_actual] = lambda: ctx.ahora
    app.dependency_overrides[enviador_push] = lambda: ctx.enviador
    yield TestClient(app)
    app.dependency_overrides.clear()


def _filas(motor: Engine, sql: str, **parametros) -> list[tuple]:
    with motor.connect() as c:
        return [tuple(f) for f in c.execute(text(sql), parametros).all()]


def _aviso(motor: Engine, perfil_id, creada: datetime, tipo: str = "sistema", leida: bool = False) -> uuid.UUID:
    with motor.begin() as c:
        return c.execute(
            text("insert into notificaciones (perfil_id, tipo, titulo, cuerpo, url, creada, leida_en)"
                 " values (:p, :tipo, 'Hola', 'Practica', '/inicio', :creada, :leida) returning id"),
            {"p": perfil_id, "tipo": tipo, "creada": creada, "leida": creada if leida else None},
        ).scalar_one()


def _despachar(cliente: TestClient) -> dict:
    r = cliente.post("/v1/interno/notificaciones/despachar", headers={"X-Cron-Secreto": SECRETO})
    assert r.status_code == 200, r.text
    return r.json()


def test_campana(cliente, ctx, base):
    vieja = _aviso(base, USUARIO.id, AHORA - timedelta(days=1), leida=True)
    nueva = _aviso(base, USUARIO.id, AHORA, tipo="racha_en_riesgo")
    ajena = _aviso(base, OTRO.id, AHORA)
    cuerpo = ok(cliente.get("/v1/notificaciones"), "lista_notificaciones")
    assert [n["id"] for n in cuerpo["notificaciones"]] == [str(nueva), str(vieja)] and cuerpo["sin_leer"] == 1

    assert ok(cliente.post(f"/v1/notificaciones/{nueva}/leida"), "notificacion")["leida"] is True
    ctx.ahora = AHORA + timedelta(hours=3)
    assert ok(cliente.post(f"/v1/notificaciones/{nueva}/leida"), "notificacion")["leida"] is True
    assert _filas(base, "select leida_en from notificaciones where id = :id", id=nueva) == [(AHORA,)]
    assert ok(cliente.get("/v1/notificaciones"), "lista_notificaciones")["sin_leer"] == 0

    error(cliente.post(f"/v1/notificaciones/{ajena}/leida"), 404, "NO_ENCONTRADO")
    assert _filas(base, "select leida_en from notificaciones where id = :id", id=ajena) == [(None,)]


def test_preferencias(cliente, ctx, base):
    assert ok(cliente.get("/v1/notificaciones/preferencias"), "preferencias_notificacion") == {
        "recordatorio_activo": True, "hora_recordatorio": None, "push_activo": False}
    for cuerpo in ({"recordatorio_activo": True, "hora_recordatorio": 7, "push_activo": True},
                   {"recordatorio_activo": False, "hora_recordatorio": None, "push_activo": False}):
        assert ok(cliente.put("/v1/notificaciones/preferencias", json=cuerpo), "preferencias_notificacion") == cuerpo
        assert ok(cliente.get("/v1/notificaciones/preferencias"), "preferencias_notificacion") == cuerpo
    assert _filas(base, "select count(*) from preferencias_notificacion") == [(1,)]
    ctx.perfil = ADMIN  # el admin también tiene las suyas
    assert ok(cliente.get("/v1/notificaciones/preferencias"), "preferencias_notificacion")["recordatorio_activo"]


def suscripcion(n, auth: str = "auth-de-ejemplo") -> dict:
    return {"endpoint": f"https://fcm.googleapis.com/fcm/send/s/{n}", "expirationTime": None,
            "keys": {"p256dh": "BClave-p256dh-de-ejemplo", "auth": auth}}


A = "https://fcm.googleapis.com/fcm/send/s/a"


def test_suscripciones(cliente, ctx, base):
    sql = "select perfil_id, auth, user_agent from suscripciones_push where endpoint = :e"
    assert cliente.post("/v1/notificaciones/suscripcion", json=suscripcion("a"),
                        headers={"User-Agent": "N" * 400}).status_code == 204
    assert _filas(base, sql, e=A) == [(USUARIO.id, "auth-de-ejemplo", "N" * 300)]
    # El mismo navegador con otra cuenta: pasa a esa cuenta, con las llaves nuevas.
    ctx.perfil = OTRO
    assert cliente.post("/v1/notificaciones/suscripcion", json=suscripcion("a", "otra-auth")).status_code == 204
    assert _filas(base, sql, e=A) == [(OTRO.id, "otra-auth", "testclient")]
    # Laura ya no puede borrarla; Pedro sí.
    ctx.perfil = USUARIO
    assert cliente.request("DELETE", "/v1/notificaciones/suscripcion", json=suscripcion("a")).status_code == 204
    assert len(_filas(base, sql, e=A)) == 1
    ctx.perfil = OTRO
    assert cliente.request("DELETE", "/v1/notificaciones/suscripcion", json=suscripcion("a")).status_code == 204
    assert _filas(base, sql, e=A) == []
    # Un servicio push que no es de la lista no se guarda (SSRF).
    colado = suscripcion("x") | {"endpoint": "https://fcm.googleapis.com.evil.test/s/x"}
    assert cliente.post("/v1/notificaciones/suscripcion", json=colado).status_code == 422
    assert _filas(base, sql, e=colado["endpoint"]) == []
    # Solo quedan las más recientes.
    for n in range(MAX_SUSCRIPCIONES + 3):
        cliente.post("/v1/notificaciones/suscripcion", json=suscripcion(n))
    quedan = _filas(base, "select endpoint from suscripciones_push where perfil_id = :p", p=OTRO.id)
    assert sorted(e for (e,) in quedan) == sorted(suscripcion(n)["endpoint"] for n in range(3, MAX_SUSCRIPCIONES + 3))


def _preparar_despacho(base: Engine) -> None:
    with base.begin() as c:
        # Laura: racha de 4 hasta ayer, recordatorio a las 7 p. m., push activo y dos navegadores (uno vencido).
        c.execute(text("update juego set racha = 4, ultima_practica = :ayer where servidor_id = :s"),
                  {"ayer": AYER, "s": SERVIDOR_USUARIO})
        # Pedro ya practicó hoy: nada. Ana no tiene servidor: solo recordatorio. El admin no practica: nada.
        c.execute(text("update juego set racha = 9, ultima_practica = :hoy where servidor_id = :s"),
                  {"hoy": HOY, "s": SERVIDOR_OTRO})
        for perfil_id, push in ((USUARIO.id, True), (OTRO.id, True), (SIN_SERVIDOR.id, False), (ADMIN.id, True)):
            c.execute(text("insert into preferencias_notificacion (perfil_id, hora_recordatorio, push_activo)"
                           " values (:p, 19, :push)"), {"p": perfil_id, "push": push})
        for endpoint, perfil_id in (("https://fcm.googleapis.com/fcm/send/laura", USUARIO.id),
                                    ("https://fcm.googleapis.com/fcm/send/laura-410", USUARIO.id),
                                    ("https://fcm.googleapis.com/fcm/send/ana", SIN_SERVIDOR.id),
                                    ("https://fcm.googleapis.com/fcm/send/admin", ADMIN.id),
                                    # Guardada antes de la lista de servicios push: no se le envía y se borra.
                                    ("https://169.254.169.254/latest/meta-data/", USUARIO.id)):
            c.execute(text("insert into suscripciones_push (perfil_id, endpoint, p256dh, auth)"
                           " values (:p, :e, 'BClave', 'auth')"), {"p": perfil_id, "e": endpoint})


def test_despachar(cliente, ctx, base):
    _preparar_despacho(base)
    # Un recordatorio de ayer (Bogotá) no cuenta para hoy.
    _aviso(base, USUARIO.id, datetime(2026, 12, 12, 4, 59, tzinfo=UTC), tipo="recordatorio")

    cuerpo = _despachar(cliente)
    assert cuerpo == {"fecha": "2026-12-12", "hora": 19, "ocupado": False, "recordatorios": 2, "rachas_en_riesgo": 1,
                      "push_disponible": True, "push_enviados": 2, "push_fallidos": 0, "push_bloqueados": 1,
                      "suscripciones_borradas": 2}
    hoy = "select perfil_id, tipo, titulo, url from notificaciones where creada >= '2026-12-12T05:00Z' order by 1, 2"
    assert _filas(base, hoy) == sorted([
        (USUARIO.id, "racha_en_riesgo", "¡Tu racha de 4 días está en riesgo!", "/inicio"),
        (USUARIO.id, "recordatorio", "¡Es hora de practicar!", "/inicio"),
        (SIN_SERVIDOR.id, "recordatorio", "¡Es hora de practicar!", "/inicio"),
    ])
    assert sorted(e for e, _ in ctx.enviador.enviados) == ["https://fcm.googleapis.com/fcm/send/laura"] * 2 + [
        "https://fcm.googleapis.com/fcm/send/laura-410"] * 2  # Ana no tiene push activo
    ids = {str(i) for (i,) in _filas(base, "select id from notificaciones where perfil_id = :p and creada >= :d",
                                     p=USUARIO.id, d=datetime(2026, 12, 12, 5, tzinfo=UTC))}
    assert {d["id"] for _, d in ctx.enviador.enviados} == ids
    assert _filas(base, "select endpoint from suscripciones_push where perfil_id = :p", p=USUARIO.id) == [
        ("https://fcm.googleapis.com/fcm/send/laura",)]

    # Otra vez a la misma hora y a la siguiente: no se repite nada.
    ctx.enviador = EnviadorFalso()
    for ahora in (AHORA, AHORA + timedelta(hours=1)):
        ctx.ahora = ahora
        cuerpo = _despachar(cliente)
        assert (cuerpo["recordatorios"], cuerpo["rachas_en_riesgo"], cuerpo["push_enviados"]) == (0, 0, 0)
    assert len(_filas(base, hoy)) == 3 and ctx.enviador.enviados == []

    # Al otro día a las 7 p. m.: recordatorio para los tres usuarios. Laura ya perdió la racha (practicó
    # anteayer); la de Pedro (practicó el 12) ahora está en riesgo.
    ctx.ahora = AHORA + timedelta(days=1)
    cuerpo = _despachar(cliente)
    assert (cuerpo["fecha"], cuerpo["recordatorios"], cuerpo["rachas_en_riesgo"]) == ("2026-12-13", 3, 1)
    assert _filas(base, "select perfil_id from notificaciones where tipo = 'racha_en_riesgo' and creada >= :d",
                  d=datetime(2026, 12, 13, 5, tzinfo=UTC)) == [(OTRO.id,)]


def test_despachar_sin_vapid(cliente, ctx, base):
    _preparar_despacho(base)
    ctx.enviador = None
    cuerpo = _despachar(cliente)
    assert (cuerpo["push_disponible"], cuerpo["recordatorios"], cuerpo["push_enviados"]) == (False, 2, 0)
    assert _filas(base, "select count(*) from suscripciones_push") == [(5,)]  # sin push no se toca ninguna


def test_despachar_ocupado(cliente, base):
    _preparar_despacho(base)
    with base.connect() as otra:  # otro despacho con el candado tomado
        otra.execute(text("begin"))
        otra.execute(text("select pg_advisory_xact_lock(:k)"), {"k": LLAVE_DESPACHO})
        cuerpo = _despachar(cliente)
        otra.execute(text("rollback"))
    assert cuerpo["ocupado"] is True and cuerpo["recordatorios"] == 0
    assert _filas(base, "select count(*) from notificaciones") == [(0,)]
    assert _despachar(cliente)["recordatorios"] == 2  # ya suelto


def test_borrar_el_perfil_borra_sus_avisos(cliente, base):
    _preparar_despacho(base)
    _despachar(cliente)
    with base.begin() as c:
        c.execute(text("delete from perfiles where id = :p"), {"p": SIN_SERVIDOR.id})
    for tabla in ("notificaciones", "suscripciones_push", "preferencias_notificacion"):
        assert _filas(base, f"select count(*) from {tabla} where perfil_id = :p", p=SIN_SERVIDOR.id) == [(0,)]

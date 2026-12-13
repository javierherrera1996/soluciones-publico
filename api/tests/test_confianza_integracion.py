"""Opcional: los juegos de confianza y el pop-up con las consultas reales contra un Postgres LOCAL con pgvector.

Se salta si no hay PRUEBA_DATABASE_URL (en la CI no la hay). Con el docker-compose del repo:

    PRUEBA_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres \
        .venv/bin/pytest tests/test_confianza_integracion.py

Crea una base temporal, corre las migraciones, siembra dos colegas de entidades distintas, la cuenta demo y tres
jugadores sintéticos, y la borra al final. Solo se reemplazan `usuario_actual`, el reloj y el sorteo.
"""

import json
import os
import subprocess
import sys
import uuid
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool
from test_confianza import AHORA, DECISIONES, DEMO, MANANA, Contexto, aceptar, estado, jugar, resultados
from test_practica import ADMIN, OTRO, USUARIO, error, ok

from app.auth import usuario_actual
from app.config import Config, config
from app.db import sesion
from app.main import app
from app.routers.confianza import ahora_confianza, azar_confianza

URL = os.environ.get("PRUEBA_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not URL, reason="sin PRUEBA_DATABASE_URL (Postgres local con pgvector)")

API = Path(__file__).resolve().parents[1]
SERVIDOR_USUARIO, SERVIDOR_OTRO, SERVIDOR_DEMO = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()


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
    nombre = f"cuidadores_confianza_{uuid.uuid4().hex[:8]}"
    servidor = create_engine(url, isolation_level="AUTOCOMMIT", poolclass=NullPool)
    with servidor.connect() as c:
        c.execute(text(f'create database "{nombre}"'))
    url_prueba = url.set(database=nombre)
    monkeypatch.setenv("DATABASE_URL", url_prueba.render_as_string(hide_password=False))
    _limpiar_caches()
    motor = create_engine(url_prueba, poolclass=NullPool)
    try:
        _alembic("upgrade", "head")
        with motor.begin() as c:
            entidades = c.execute(text("select id from entidades order by nombre limit 3")).scalars().all()
            assert len(entidades) == 3, "la semilla 0002 trae entidades"
            for servidor_id, alias, entidad in ((SERVIDOR_USUARIO, "Laura", entidades[0]),
                                                (SERVIDOR_OTRO, "Pedro", entidades[1]),
                                                (SERVIDOR_DEMO, "Demo", entidades[2])):
                c.execute(text("insert into servidores (id, alias, entidad_id) values (:id, :alias, :entidad)"),
                          {"id": servidor_id, "alias": alias, "entidad": entidad})
            for perfil, servidor_id in ((USUARIO, SERVIDOR_USUARIO), (OTRO, SERVIDOR_OTRO), (DEMO, SERVIDOR_DEMO),
                                        (ADMIN, None)):
                c.execute(
                    text("insert into perfiles (id, correo, nombre, rol, proveedor, es_demo, servidor_id)"
                         " values (:id, :correo, :nombre, :rol, :proveedor, :es_demo, :servidor_id)"),
                    perfil.model_dump(include={"id", "correo", "nombre", "rol", "proveedor", "es_demo"})
                    | {"servidor_id": servidor_id},
                )
            for n in range(3):  # jugadores sintéticos de la entidad de Pedro, con los cuatro juegos
                s = c.execute(text("insert into servidores (alias, entidad_id, sintetico) values (:a, :e, true)"
                                   " returning id"), {"a": f"Sintético {n}", "e": entidades[1]}).scalar_one()
                for juego, decision in DECISIONES.items():
                    c.execute(text("insert into decisiones_confianza (servidor_id, ronda, juego, decision, sintetico,"
                                   " creado) values (:s, 'base', :j, cast(:d as jsonb), true, :c)"),
                              {"s": s, "j": juego, "d": json.dumps(decision),
                               "c": AHORA - timedelta(days=30)})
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
    app.dependency_overrides[ahora_confianza] = lambda: ctx.ahora
    app.dependency_overrides[azar_confianza] = lambda: (lambda: ctx.azar)
    yield TestClient(app)
    app.dependency_overrides.clear()


def _filas(motor: Engine, sql: str, **parametros) -> list[tuple]:
    with motor.connect() as c:
        return [tuple(f) for f in c.execute(text(sql), parametros).all()]


def test_flujo_completo_con_colegas_y_sinteticos(cliente, ctx, base):
    # Laura y Pedro aceptan y juegan la base hoy; mañana se emparejan entre ellos (otra entidad) y con sintéticos.
    for perfil in (USUARIO, OTRO):
        ctx.perfil = perfil
        assert estado(cliente)["consentimiento"]["aceptado"] is False
        aceptar(cliente)
        for juego in DECISIONES:
            assert jugar(cliente, juego)["resultado"] is None
    ctx.perfil = USUARIO
    error(cliente.post("/v1/confianza/decisiones", json={"ronda": "semana4", "juego": "dictador",
                                                          "decision": {"da": 1}}), 422, "VALIDACION")
    assert jugar(cliente, "dictador", decision={"da": 0})["decision"] == DECISIONES["dictador"]  # no cambia
    assert resultados(cliente)["resultados"] == []

    ctx.ahora = MANANA
    listos = resultados(cliente)
    assert [r["juego"] for r in listos["resultados"]] == list(DECISIONES)
    por_juego = {r["juego"]: r for r in listos["resultados"]}
    assert por_juego["dictador"]["contraparte"] == "colega"  # Pedro, de otra entidad
    assert por_juego["bienes_publicos"]["contraparte"] == "mixto"  # Pedro y dos sintéticos
    assert listos["xp_bonus"] == listos["fichas_totales"] > 0

    # Pedro quedó pagado en los dos sentidos sin abrir la app.
    pagados = _filas(base, "select count(*) from resultados_confianza r join decisiones_confianza d"
                           " on d.id = r.decision_id where d.servidor_id = :s", s=SERVIDOR_OTRO)
    assert pagados == [(4,)]
    eventos = _filas(base, "select perfil_id, (datos->>'xp')::int from eventos where tipo = 'fichas_confianza'")
    assert {p for p, _ in eventos} == {USUARIO.id, OTRO.id} and len(eventos) == 8
    assert sum(x for p, x in eventos if p == USUARIO.id) == listos["fichas_totales"]

    hoy = estado(cliente)
    assert hoy["ronda_disponible"] is None and hoy["resultados_listos"] == 4
    assert hoy["rondas"][1]["abre"] == "2027-01-09"

    # Repetir no paga dos veces.
    assert resultados(cliente) == listos
    assert _filas(base, "select count(*) from eventos where tipo = 'fichas_confianza'") == [(8,)]


def test_demo_al_instante_y_sin_tocar_a_nadie(cliente, ctx, base):
    ctx.perfil = DEMO
    aceptar(cliente)
    guardada = jugar(cliente, "confianza", ronda="semana8")
    assert guardada["resultado"]["contraparte"] == "sintetico"
    otra_vez = jugar(cliente, "confianza", ronda="semana8", decision={"envia": 10, "devuelve": DECISIONES[
        "confianza"]["devuelve"]})
    assert otra_vez["resultado"]["detalle"]["como_quien_envia"]["enviaste"] == 10
    assert _filas(base, "select count(*) from decisiones_confianza where servidor_id = :s", s=SERVIDOR_DEMO) == [(1,)]
    assert _filas(base, "select count(*) from resultados_confianza") == [(1,)]


def test_cron_paga_lo_listo(cliente, ctx, base, monkeypatch):
    ctx.perfil = USUARIO
    aceptar(cliente)
    jugar(cliente, "bienes_publicos")
    monkeypatch.setenv("CRON_SECRETO", "secreto-de-prueba")
    config.cache_clear()
    ctx.ahora = MANANA
    r = cliente.post("/v1/interno/confianza/emparejar", headers={"X-Cron-Secreto": "secreto-de-prueba"})
    assert r.status_code == 200 and r.json() == {"resultados": 1}
    assert _filas(base, "select fichas > 0, detalle->>'contraparte' from resultados_confianza") == [(True, "sintetico")]


def test_popup_sorteo_una_vez_visto_e_inicios(cliente, ctx, base):
    ctx.perfil, ctx.azar = USUARIO, 0.2
    assert ok(cliente.get("/v1/confianza/popup"), "confianza_popup") == {"mostrar": True}
    ctx.azar = 0.9
    assert cliente.get("/v1/confianza/popup").json() == {"mostrar": True}
    sorteo = _filas(base, "select pop_up_asignado, pop_up_sorteado = :a from servidores where id = :s",
                    s=SERVIDOR_USUARIO, a=AHORA)
    assert sorteo == [(True, True)]
    assert cliente.post("/v1/confianza/popup/visto").status_code == 204
    assert cliente.post("/v1/confianza/popup/respuesta", json={"acepto": False}).status_code == 204
    assert cliente.get("/v1/confianza/popup").json() == {"mostrar": False}
    eventos = _filas(base, "select tipo, datos from eventos where perfil_id = :p order by id", p=USUARIO.id)
    assert eventos == [("popup_mostrado", {"pop_up_asignado": True}), ("popup_respuesta", {"acepto": False})]

    ctx.perfil = OTRO  # le toca 0,9: sin invitación
    assert cliente.get("/v1/confianza/popup").json() == {"mostrar": False}
    assert _filas(base, "select pop_up_asignado from servidores where id = :s", s=SERVIDOR_OTRO) == [(False,)]

    for origen in ("popup_random", "boton_normal"):
        assert cliente.post("/v1/practica/inicio", json={"origen": origen}).status_code == 204
    inicios = _filas(base, "select servidor_id, origen from inicios_practica order by id")
    assert inicios == [(SERVIDOR_OTRO, "popup_random"), (SERVIDOR_OTRO, "boton_normal")]

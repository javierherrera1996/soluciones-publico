"""GET /v1/sesion/hoy y GET /v1/yo/dominio (agente T), con los repositorios reales sobre SQLite en memoria.

Las tablas salen de los modelos (con las reglas de `planes_sesion` y `linucb_brazos` de la migración 0009); los
eventos y el dominio se escriben como lo harían el motor y los juegos. Cada salida se valida contra su schema.
Nunca se conecta a Supabase.
"""

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, Engine, create_engine, event, insert, select
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from sqlalchemy.schema import CreateTable
from test_practica import ADMIN, USUARIO, error, ok
from test_preguntas_admin import HABILIDADES, _crear_preguntas, _funciones_de_postgres

from app.auth import usuario_actual
from app.db import modelos as m
from app.db.sesion import obtener_sesion
from app.main import app
from app.motor.config import ConfigMotor, config_motor
from app.motor.servicio import ahora_utc
from app.sesion.juegos import JUEGOS
from app.sesion.plan import DIMENSION_CONTEXTO

AHORA = datetime(2026, 12, 12, 15, 0, tzinfo=UTC)  # 10:00 a. m. en Bogotá
HOY = date(2026, 12, 12)
DIA = timedelta(days=1)
SERVIDOR = uuid.UUID("aaaaaaaa-0000-4000-8000-0000000000a1")


@compiles(BigInteger, "sqlite")
def _bigint_en_sqlite(_tipo, _compilador, **_kw) -> str:
    return "INTEGER"  # en SQLite, solo INTEGER PRIMARY KEY se numera solo (como identity en Postgres)


TABLAS = [m.Entidad, m.Servidor, m.Perfil, m.Habilidad, m.Dominio, m.PlanSesion, m.BrazoLinUCB, m.Documento]


def motor_sesion() -> Engine:
    motor = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    event.listen(motor, "connect", _funciones_de_postgres)
    m.Base.metadata.create_all(motor, tables=[t.__table__ for t in TABLAS])
    with motor.begin() as conexion:
        _crear_preguntas(conexion)
        m.RespuestaPregunta.__table__.create(conexion)
        ddl = str(CreateTable(m.Evento.__table__).compile(dialect=conexion.dialect)).replace("'{}'::jsonb", "'{}'")
        conexion.exec_driver_sql(ddl)
    with Session(motor) as s:
        s.add_all(m.Habilidad(id=i, nombre=n, criterios=[]) for i, n in HABILIDADES.items())
        s.add(m.Servidor(id=SERVIDOR, alias="Laura", canal="ventanilla"))
        s.flush()
        s.add(m.Perfil(id=USUARIO.id, correo=USUARIO.correo, nombre=USUARIO.nombre, rol="usuario", servidor_id=SERVIDOR))
        s.commit()
    return motor


class Reloj:
    def __init__(self):
        self.ahora = AHORA


@pytest.fixture
def motor():
    return motor_sesion()


@pytest.fixture
def reloj():
    return Reloj()


@pytest.fixture
def cliente(motor, reloj):
    def sesion():
        with Session(motor, expire_on_commit=False) as s:
            yield s

    app.dependency_overrides[obtener_sesion] = sesion
    app.dependency_overrides[usuario_actual] = lambda: USUARIO
    app.dependency_overrides[ahora_utc] = lambda: reloj.ahora
    app.dependency_overrides[config_motor] = lambda: ConfigMotor(_env_file=None)
    yield TestClient(app)
    app.dependency_overrides.clear()


def evento(motor, tipo: str, creado: datetime, **datos) -> None:
    with Session(motor) as s:
        s.execute(insert(m.Evento.__table__).values(perfil_id=USUARIO.id, tipo=tipo, datos=datos, creado=creado))
        s.commit()


def dominio(motor, habilidad: str, p: float, intentos: int = 3, actualizado: datetime = AHORA - DIA, dominada_en=None):
    with Session(motor) as s:
        s.merge(m.Dominio(servidor_id=SERVIDOR, habilidad_id=habilidad, p_dominio=p, theta=0.0, intentos=intentos,
                          dominada_en=dominada_en, actualizado=actualizado))
        s.commit()


def planes(motor) -> list[m.PlanSesion]:
    with Session(motor) as s:
        return list(s.scalars(select(m.PlanSesion).order_by(m.PlanSesion.id)))


def brazos(motor) -> dict[tuple[str, str], m.BrazoLinUCB]:
    with Session(motor) as s:
        return {(b.momento, b.juego): b for b in s.scalars(select(m.BrazoLinUCB))}


# GET /v1/sesion/hoy ------------------------------------------------------------------------------------------------


def test_el_plan_de_hoy_cumple_el_contrato_y_se_guarda(cliente, motor):
    sesion = ok(cliente.get("/v1/sesion/hoy"), "sesion_hoy")
    assert sesion["fecha"] == "2026-12-12"
    assert [x["momento"] for x in sesion["momentos"]] == ["calentamiento", "reto", "bonus"]
    assert (sesion["hechos"], sesion["total"], sesion["completa"]) == (0, 3, False)
    assert {x["dimension"] for x in sesion["momentos"]} == {"tecnica", "socioemocional", "estrategica"}
    for x in sesion["momentos"]:
        assert x["estado"] == "pendiente"
        assert x["ruta"] == f"{JUEGOS[x['juego']].ruta}?habilidad={x['habilidad_id']}&momento={x['momento']}"
        assert x["habilidad"] == HABILIDADES[x["habilidad_id"]]
        assert x["xp_doble"] is (x["momento"] == "bonus")
    assert sesion["momentos"][0]["cantidad"] == (3 if sesion["momentos"][0]["juego"] == "pregunta_manual" else 1)
    # Autocuidado en P(L0) = 0,30: sugiere una pausa activa.
    assert sesion["pausa_activa"]["ruta"] == "/pausa"
    guardados = planes(motor)
    assert [(p.fecha, p.momento) for p in guardados] == [(HOY, "calentamiento"), (HOY, "reto"), (HOY, "bonus")]
    assert all(len(p.contexto) == DIMENSION_CONTEXTO and p.contexto[-3:] == [1.0, 0.0, 0.0] for p in guardados)  # ventanilla
    # Todo el día es el mismo plan, aunque cambie el dominio.
    dominio(motor, "empatia", 0.9)
    assert ok(cliente.get("/v1/sesion/hoy"), "sesion_hoy")["momentos"][1]["juego"] == sesion["momentos"][1]["juego"]
    assert len(planes(motor)) == 3


def test_un_momento_hecho_premia_a_linucb_con_lo_que_subio_el_dominio(cliente, motor, reloj):
    sesion = ok(cliente.get("/v1/sesion/hoy"), "sesion_hoy")
    reto = sesion["momentos"][1]
    reloj.ahora = AHORA + timedelta(minutes=10)
    dominio(motor, reto["habilidad_id"], 0.42, actualizado=reloj.ahora)
    evento(motor, "juego_completado", AHORA + timedelta(minutes=8), juego=reto["juego"], momento="reto", aciertos=3, total=4,
           habilidades=[reto["habilidad_id"]])
    sesion = ok(cliente.get("/v1/sesion/hoy"), "sesion_hoy")
    assert [x["estado"] for x in sesion["momentos"]] == ["pendiente", "hecho", "pendiente"]
    assert (sesion["hechos"], sesion["completa"]) == (1, False)
    assert sesion["momentos"][1]["p_dominio"] == pytest.approx(0.42)
    fila = next(p for p in planes(motor) if p.momento == "reto")
    assert fila.recompensa == pytest.approx(0.12, abs=1e-4)  # 0,42 − 0,30
    brazo = brazos(motor)[("reto", reto["juego"])]
    assert brazo.n == 1 and brazo.b == pytest.approx([0.12 * x for x in fila.contexto], abs=1e-4)
    # Volver a abrir la sesión no premia dos veces.
    ok(cliente.get("/v1/sesion/hoy"), "sesion_hoy")
    assert brazos(motor)[("reto", reto["juego"])].n == 1


def test_tres_respuestas_y_el_reto_completan_la_sesion(cliente, motor):
    sesion = ok(cliente.get("/v1/sesion/hoy"), "sesion_hoy")
    calentamiento, reto = sesion["momentos"][0], sesion["momentos"][1]
    if calentamiento["juego"] == "pregunta_manual":
        for minuto in (1, 2, 3):
            evento(motor, "respuesta_pregunta", AHORA + timedelta(minutes=minuto), habilidad_id=calentamiento["habilidad_id"])
    else:
        evento(motor, "juego_completado", AHORA + timedelta(minutes=3), juego=calentamiento["juego"], momento="calentamiento")
    evento(motor, "juego_completado", AHORA + timedelta(minutes=9), juego=reto["juego"], momento="reto")
    evento(motor, "juego_completado", AHORA - 2 * DIA, juego="la_fila", momento="bonus")  # de otro día: no cuenta
    sesion = ok(cliente.get("/v1/sesion/hoy"), "sesion_hoy")
    assert (sesion["hechos"], sesion["completa"]) == (2, True)
    assert sesion["momentos"][2]["estado"] == "pendiente"


def test_al_otro_dia_hay_plan_nuevo_y_el_reto_cambia_de_tipo(cliente, motor, reloj):
    ayer = ok(cliente.get("/v1/sesion/hoy"), "sesion_hoy")["momentos"][1]
    reloj.ahora = AHORA + DIA
    hoy = ok(cliente.get("/v1/sesion/hoy"), "sesion_hoy")
    assert hoy["fecha"] == "2026-12-13"
    assert hoy["momentos"][1]["juego"] != ayer["juego"]
    assert JUEGOS[hoy["momentos"][1]["juego"]].tipo != JUEGOS[ayer["juego"]].tipo
    assert len(planes(motor)) == 6


def test_un_repaso_vencido_va_en_el_calentamiento(cliente, motor):
    dominio(motor, "empatia", 0.97, intentos=12, actualizado=AHORA - 4 * DIA, dominada_en=AHORA - 4 * DIA)
    calentamiento = ok(cliente.get("/v1/sesion/hoy"), "sesion_hoy")["momentos"][0]
    assert (calentamiento["juego"], calentamiento["habilidad_id"], calentamiento["motivo"]) == (
        "pregunta_manual", "empatia", "repaso",
    )


def test_sin_pausa_si_el_autocuidado_va_bien(cliente, motor):
    dominio(motor, "autocuidado", 0.7)
    assert ok(cliente.get("/v1/sesion/hoy"), "sesion_hoy")["pausa_activa"] is None


def test_solo_el_rol_usuario(cliente):
    app.dependency_overrides[usuario_actual] = lambda: ADMIN
    error(cliente.get("/v1/sesion/hoy"), 403, "SIN_PERMISO")
    error(cliente.get("/v1/yo/dominio"), 403, "SIN_PERMISO")


# GET /v1/yo/dominio ------------------------------------------------------------------------------------------------


def test_dominio_por_dimension(cliente, motor):
    dominio(motor, "empatia", 0.96, intentos=12)
    dominio(motor, "manejo_conflicto", 0.45)
    dominio(motor, "lenguaje_claro", 0.7)
    r = ok(cliente.get("/v1/yo/dominio"), "dominio_dimensiones")
    assert [d["id"] for d in r["dimensiones"]] == ["tecnica", "socioemocional", "estrategica"]
    assert [d["nombre"] for d in r["dimensiones"]] == ["Técnicas", "Socioemocionales", "Estratégicas"]
    tecnica, socio, estrategica = r["dimensiones"]
    assert tecnica["avance"] == pytest.approx((0.3 * 3 + 0.7) / 4, abs=1e-4)
    assert socio["avance"] == pytest.approx((0.96 + 0.45 + 0.3) / 3, abs=1e-4)
    assert (estrategica["avance"], estrategica["nivel"]) == (0.3, "aprendiendo")
    assert r["mas_debil"] == "estrategica"
    # De la más débil a la más fuerte, con nivel e intentos.
    assert [h["id"] for h in socio["habilidades"]] == ["autocuidado", "manejo_conflicto", "empatia"]
    assert socio["habilidades"][2] == {"id": "empatia", "nombre": "Empatía", "p_dominio": 0.96, "nivel": "dominada", "intentos": 12}
    assert sum(len(d["habilidades"]) for d in r["dimensiones"]) == 10

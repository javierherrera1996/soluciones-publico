"""La autoevaluación de la práctica (sprint 1) alimenta el BKT (HAC-25, SPEC §7): por cada habilidad del caso, cada
criterio de esa habilidad es un intento y 0,7 o más es acierto. Sin base: repositorios en memoria."""

import uuid
from datetime import UTC, date, datetime
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from test_practica import ADMIN, AUTOEVALUACION, SERVIDOR_USUARIO, USUARIO, RepositorioFalso, error, ok
from test_preguntas_usuario import RepositorioMotorFalso

from app.auth import usuario_actual
from app.main import app
from app.motor.bkt import actualizar_bkt, para_guardar
from app.motor.repositorio import repositorio_motor
from app.motor.selector import EstadoHabilidad
from app.motor.servicio import MotorPractica, ahora_utc, motor_practica, registrar_autoevaluacion, tras_observar
from app.practica.repositorio import repositorio_practica
from app.routers.practica import fecha_de_hoy

AHORA = datetime(2026, 12, 12, 15, 0, tzinfo=UTC)
RESPUESTA = UUID("bbbbbbbb-0000-4000-8000-000000000001")


def p_tras(*aciertos: bool, p: float = 0.30) -> float:
    for a in aciertos:
        p = actualizar_bkt(p, a)
    return para_guardar(p)


@pytest.fixture
def motor() -> RepositorioMotorFalso:
    return RepositorioMotorFalso()


# El servicio ------------------------------------------------------------------------------------


def test_cada_criterio_de_cada_habilidad_del_caso_es_un_intento(motor):
    motor.casos_de_respuestas[RESPUESTA] = ["lenguaje_claro", "empatia"]
    # empatia 1 → acierto, claridad 0,5 → fallo, solucion 1 → acierto, plazo 0 → fallo (en el orden de los criterios)
    registrar_autoevaluacion(motor, SERVIDOR_USUARIO, RESPUESTA, AUTOEVALUACION, AHORA)
    esperado = EstadoHabilidad(p_tras(True, False, True, False), 0.0, 4, None)
    assert motor.dominio == {(SERVIDOR_USUARIO, "empatia"): esperado, (SERVIDOR_USUARIO, "lenguaje_claro"): esperado}
    assert motor.bloqueos == ["dominio:empatia", "dominio:lenguaje_claro"]  # por id, siempre en el mismo orden
    assert motor.preguntas["alterado-p1"]["dificultad_b"] == 0.0 and motor.eventos == []


def test_parte_del_estado_que_ya_tenia(motor):
    motor.casos_de_respuestas[RESPUESTA] = ["empatia"]
    motor.dominio[(SERVIDOR_USUARIO, "empatia")] = EstadoHabilidad(0.5, 0.8, 10, None)
    registrar_autoevaluacion(motor, SERVIDOR_USUARIO, RESPUESTA, AUTOEVALUACION, AHORA)
    assert motor.dominio[(SERVIDOR_USUARIO, "empatia")] == EstadoHabilidad(
        p_tras(True, False, True, False, p=0.5), 0.8, 14, None  # theta no cambia: la autoevaluación no tiene Elo
    )


def test_solo_cuentan_los_criterios_de_cada_habilidad(motor):
    motor.casos_de_respuestas[RESPUESTA] = ["empatia", "gestion_peticiones"]
    motor.tabla_habilidades["empatia"] = ("Empatía", ["empatia"])
    motor.tabla_habilidades["gestion_peticiones"] = ("Gestión de peticiones", ["solucion", "plazo", "no_calificado"])
    registrar_autoevaluacion(motor, SERVIDOR_USUARIO, RESPUESTA, AUTOEVALUACION, AHORA)
    assert motor.dominio[(SERVIDOR_USUARIO, "empatia")] == EstadoHabilidad(p_tras(True), 0.0, 1, None)
    assert motor.dominio[(SERVIDOR_USUARIO, "gestion_peticiones")] == EstadoHabilidad(p_tras(True, False), 0.0, 2, None)


def test_puntaje_07_o_mas_es_acierto(motor):
    motor.casos_de_respuestas[RESPUESTA] = ["empatia"]
    motor.tabla_habilidades["empatia"] = ("Empatía", ["empatia", "claridad"])
    registrar_autoevaluacion(motor, SERVIDOR_USUARIO, RESPUESTA, {"empatia": 0.7, "claridad": 0.69}, AHORA)
    assert motor.dominio[(SERVIDOR_USUARIO, "empatia")].p_dominio == p_tras(True, False)


def test_todo_en_1_llega_a_dominarla_y_guarda_la_fecha(motor):
    motor.casos_de_respuestas[RESPUESTA] = ["empatia"]
    registrar_autoevaluacion(motor, SERVIDOR_USUARIO, RESPUESTA, dict.fromkeys(AUTOEVALUACION, 1), AHORA)
    estado = motor.dominio[(SERVIDOR_USUARIO, "empatia")]
    assert estado.p_dominio == p_tras(True, True, True, True) >= 0.95 and estado.dominada_en == AHORA


@pytest.mark.parametrize("habilidades", [[], ["no_existe"]])
def test_sin_habilidades_conocidas_no_hace_nada(motor, habilidades):
    motor.casos_de_respuestas[RESPUESTA] = habilidades
    registrar_autoevaluacion(motor, SERVIDOR_USUARIO, RESPUESTA, AUTOEVALUACION, AHORA)
    assert motor.dominio == {} and motor.bloqueos == []


def test_tras_observar():
    inicial = EstadoHabilidad()
    assert tras_observar(inicial, [], AHORA) == inicial
    assert tras_observar(inicial, [True], AHORA) == EstadoHabilidad(0.7098, 0.0, 1, None)
    ya = datetime(2026, 1, 1, tzinfo=UTC)
    assert tras_observar(EstadoHabilidad(0.99, 1.0, 9, ya), [True], AHORA).dominada_en == ya  # no se mueve


def test_motor_practica_llama_al_servicio(motor):
    motor.casos_de_respuestas[RESPUESTA] = ["empatia"]
    MotorPractica(motor, AHORA).autoevaluacion(SERVIDOR_USUARIO, RESPUESTA, AUTOEVALUACION)
    assert motor.dominio[(SERVIDOR_USUARIO, "empatia")].intentos == 4


# Por la ruta de la práctica ---------------------------------------------------------------------


@pytest.fixture
def practica() -> RepositorioFalso:
    return RepositorioFalso()


@pytest.fixture
def perfil() -> dict:
    return {"actual": USUARIO}


@pytest.fixture
def cliente(practica, motor, perfil) -> TestClient:
    """Como en la app: la ruta de autoevaluación recibe el MotorPractica de verdad, con el repositorio en memoria."""
    app.dependency_overrides[usuario_actual] = lambda: perfil["actual"]
    app.dependency_overrides[repositorio_practica] = lambda: practica
    app.dependency_overrides[fecha_de_hoy] = lambda: date(2026, 12, 12)
    app.dependency_overrides[repositorio_motor] = lambda: motor
    app.dependency_overrides[ahora_utc] = lambda: AHORA
    assert motor_practica not in app.dependency_overrides
    yield TestClient(app)
    app.dependency_overrides.clear()


def _responder(cliente, practica, motor) -> str:
    cuerpo = ok(cliente.post("/v1/respuestas", json={"caso_id": "caso-primero", "texto": "Entiendo su molestia."}),
                "respuesta_creada")
    respuesta_id = UUID(cuerpo["respuesta_id"])
    caso = practica.casos[practica.respuestas[respuesta_id].caso_id]
    motor.casos_de_respuestas[respuesta_id] = caso["habilidades"]  # lo que el real lee de respuestas → casos
    return cuerpo["respuesta_id"]


def test_la_autoevaluacion_mueve_el_dominio_de_las_habilidades_del_caso(cliente, practica, motor):
    respuesta_id = _responder(cliente, practica, motor)
    assert motor.dominio == {}  # responder no mueve el motor; autoevaluarse sí
    estado = ok(cliente.post(f"/v1/respuestas/{respuesta_id}/autoevaluacion", json=AUTOEVALUACION), "estado_juego")
    assert estado["racha"] == 1 and practica.confirmaciones == 2
    esperado = EstadoHabilidad(p_tras(True, False, True, False), 0.0, 4, None)
    assert motor.dominio == {(SERVIDOR_USUARIO, "empatia"): esperado, (SERVIDOR_USUARIO, "lenguaje_claro"): esperado}
    dominio = {h["id"]: h["p_dominio"] for h in ok(cliente.get("/v1/dominio"), "dominio")["habilidades"]}
    assert dominio == {"empatia": esperado.p_dominio, "lenguaje_claro": esperado.p_dominio,
                       "gestion_peticiones": 0.3, "manejo_conflicto": 0.3}


def test_autoevaluar_dos_veces_no_cuenta_dos_veces(cliente, practica, motor):
    respuesta_id = _responder(cliente, practica, motor)
    ok(cliente.post(f"/v1/respuestas/{respuesta_id}/autoevaluacion", json=AUTOEVALUACION), "estado_juego")
    antes = dict(motor.dominio)
    otra = dict.fromkeys(AUTOEVALUACION, 1)
    ok(cliente.post(f"/v1/respuestas/{respuesta_id}/autoevaluacion", json=otra), "estado_juego")
    assert motor.dominio == antes


def test_autoevaluacion_ajena_o_de_admin_no_mueve_el_motor(cliente, practica, motor, perfil):
    error(cliente.post(f"/v1/respuestas/{uuid.uuid4()}/autoevaluacion", json=AUTOEVALUACION), 404, "NO_ENCONTRADO")
    respuesta_id = _responder(cliente, practica, motor)
    perfil["actual"] = ADMIN
    error(cliente.post(f"/v1/respuestas/{respuesta_id}/autoevaluacion", json=AUTOEVALUACION), 403, "SIN_PERMISO")
    assert motor.dominio == {} and motor.bloqueos == []

"""El repositorio de los juegos con IA con una sesión que compila cada sentencia para Postgres (sin base).

Revisa que las consultas se armen bien (tablas, filtros, bloqueos, RETURNING) y que las filas se lean en orden.
"""

import re
import uuid
from datetime import timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy.dialects import postgresql
from test_conversacion_apoyo import AHORA, FUENTE
from test_practica import SERVIDOR_USUARIO, USUARIO

from app.agentes.costo import Uso, inicio_del_dia
from app.agentes.repositorio_juegos_ia import FilaCaso, FilaFrase, FilaTurno, RepositorioJuegosIA


class Resultado:
    def __init__(self, valor):
        self.valor = valor

    def all(self):
        return self.valor or []

    def first(self):
        return self.valor

    scalar_one = first


class SesionQueAnota:
    def __init__(self, *respuestas):
        self.sql: list[str] = []
        self.parametros: list[object] = []
        self.respuestas = list(respuestas)
        self.confirmaciones = 0

    def execute(self, sentencia, parametros=None):
        compilada = sentencia.compile(dialect=postgresql.dialect())
        self.sql.append(re.sub(r"\s+", " ", str(compilada)))
        self.parametros.append(parametros if parametros is not None else compilada.params)
        return Resultado(self.respuestas.pop(0) if self.respuestas else None)

    def commit(self):
        self.confirmaciones += 1


FILA_CASO = ("caso-conv-002", "Título", "ventanilla", ["empatia"], "Enunciado.", {"animo": "molesto"}, 0.25,
             [FUENTE], 6)
FILA_FRASE = ("tc-001", "Título", "Contexto.", "Frase.", ["jerga"], ["dato"], "Clara.", 40, ["lenguaje_claro"],
              -0.5, [FUENTE], 1)


def test_lecturas():
    sesion = SesionQueAnota(
        [("empatia", 0.4)], 1.25, 2, 3, [FILA_CASO], FILA_CASO, None, [("caso-conv-002", 2)],
        (uuid.uuid4(), SERVIDOR_USUARIO, "caso-conv-002", None, "reto", "abierta", 30, None),
        [(0, "ciudadano", "Hola.", 30), (1, "servidor", "Buenas.", None)],
        [FILA_FRASE], FILA_FRASE, [("tc-001", 4)],
    )
    repo = RepositorioJuegosIA(sesion)
    desde = inicio_del_dia(AHORA)

    assert repo.thetas(SERVIDOR_USUARIO) == {"empatia": 0.4} and "FROM dominio" in sesion.sql[-1]
    assert repo.gasto_desde(desde) == 1.25
    assert "coalesce(sum(uso_ia.costo_usd)" in sesion.sql[-1] and "uso_ia.creado >=" in sesion.sql[-1]
    assert repo.conversaciones_desde(SERVIDOR_USUARIO, desde) == 2 and "FROM conversaciones" in sesion.sql[-1]
    assert repo.intentos_traducelo_desde(SERVIDOR_USUARIO, desde) == 3 and "FROM intentos_traducelo" in sesion.sql[-1]
    assert repo.casos() == [FilaCaso(*FILA_CASO)] and sesion.sql[-1].endswith("ORDER BY casos.orden")
    assert "casos.fuentes" in sesion.sql[-1] and "respuesta_modelo" not in sesion.sql[-1]
    assert repo.caso("caso-conv-002").fuentes == [FUENTE]
    assert repo.caso("no-existe") is None
    assert repo.veces_por_caso(SERVIDOR_USUARIO) == {"caso-conv-002": 2} and "GROUP BY" in sesion.sql[-1]
    conv = repo.conversacion(uuid.uuid4(), SERVIDOR_USUARIO, bloquear=True)
    assert conv.estado == "abierta" and sesion.sql[-1].endswith("FOR UPDATE")
    assert "conversaciones.servidor_id = " in sesion.sql[-1]
    assert repo.turnos(uuid.uuid4()) == [FilaTurno(0, "ciudadano", "Hola.", 30), FilaTurno(1, "servidor", "Buenas.", None)]
    assert sesion.sql[-1].endswith("ORDER BY turnos_conversacion.n")
    assert repo.frases() == [FilaFrase(*FILA_FRASE)] and sesion.sql[-1].endswith("ORDER BY frases_traducelo.orden")
    assert repo.frase("tc-001").tiempo_s == 40
    assert repo.veces_por_frase(SERVIDOR_USUARIO) == {"tc-001": 4}
    assert sesion.confirmaciones == 0


def test_escrituras():
    conversacion_id, intento_id = uuid.uuid4(), uuid.uuid4()
    sesion = SesionQueAnota(conversacion_id, None, None, None, intento_id, None)
    repo = RepositorioJuegosIA(sesion)

    assert repo.crear_conversacion(SERVIDOR_USUARIO, "caso-conv-002", "empatia", "reto", 30, AHORA) == conversacion_id
    assert sesion.sql[-1].startswith("INSERT INTO conversaciones") and sesion.sql[-1].endswith("RETURNING conversaciones.id")
    repo.agregar_turno(conversacion_id, 0, "ciudadano", "Hola.", 30, AHORA)
    assert sesion.sql[-1].startswith("INSERT INTO turnos_conversacion")
    repo.actualizar_animo(conversacion_id, 75)
    assert sesion.sql[-1].startswith("UPDATE conversaciones SET animo=")
    repo.guardar_calificacion(conversacion_id, {"criterios": []}, AHORA)
    assert "estado=" in sesion.sql[-1] and "calificacion=" in sesion.sql[-1] and "cerrado=" in sesion.sql[-1]
    assert repo.crear_intento(SERVIDOR_USUARIO, "tc-001", "Texto.", 30.5, None, {"criterios": []}, AHORA) == intento_id
    assert sesion.sql[-1].endswith("RETURNING intentos_traducelo.id")

    usos = [Uso("evaluador", "claude-sonnet-5-5", 2000, 500, 0.009), Uso("ciudadano", "claude-haiku-5-5", 900, 80, 0.0001)]
    repo.registrar_usos(USUARIO.id, "conversacion", usos, AHORA)
    assert sesion.sql[-1].startswith("INSERT INTO uso_ia")
    filas = sesion.parametros[-1]
    assert [f["agente"] for f in filas] == ["evaluador", "ciudadano"] and filas[0]["costo_usd"] == 0.009
    assert all(f["perfil_id"] == USUARIO.id and f["juego"] == "conversacion" for f in filas)
    antes = len(sesion.sql)
    repo.registrar_usos(USUARIO.id, "conversacion", [], AHORA)
    assert len(sesion.sql) == antes  # sin usos no escribe

    repo.soltar()
    repo.confirmar()
    assert sesion.confirmaciones == 2


@pytest.mark.parametrize(("hora_utc", "dia_bogota"), [(4, 11), (5, 12), (23, 12)])
def test_el_dia_se_cuenta_en_hora_de_bogota(hora_utc, dia_bogota):
    ahora = AHORA.replace(hour=hora_utc)
    inicio = inicio_del_dia(ahora)
    assert inicio.hour == 5 and inicio.day == dia_bogota and timedelta(0) <= ahora - inicio < timedelta(days=1)


def test_uso_de_cobra_el_modelo_que_respondio_y_la_cache():
    from app.agentes.costo import uso_de

    respuesta = SimpleNamespace(model="claude-sonnet-5", usage=SimpleNamespace(
        input_tokens=1000, output_tokens=100, cache_read_input_tokens=10_000, cache_creation_input_tokens=None))
    u = uso_de(respuesta, "evaluador", "claude-sonnet-5-5")
    assert (u.modelo, u.tokens_entrada, u.tokens_salida) == ("claude-sonnet-5", 11_000, 100)
    assert u.costo_usd == pytest.approx((1000 * 2 + 10_000 * 0.2 + 100 * 10) / 1_000_000)

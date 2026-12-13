"""Calificación fija de los juegos sin IA (`app/juegos/calificar.py`) y el selector de casos (`app/juegos/selector.py`).

Funciones puras: sin base ni red. Los ítems son los ejemplos escritos a mano de `contratos/ejemplos/`.
"""

import copy
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from test_practica import cumple

from app.juegos.calificar import (
    CALIFICADORES,
    RespuestaInvalida,
    calificar_la_fila,
    calificar_que_le_falto,
    calificar_termometro,
    orden_correcto,
    vista_publica,
)
from app.juegos.selector import ItemCandidato, elegir_item, habilidad_foco
from app.motor.selector import EstadoHabilidad

EJEMPLOS = Path(__file__).resolve().parents[2] / "contratos" / "ejemplos"


def ejemplo(nombre: str) -> dict:
    return json.loads((EJEMPLOS / f"{nombre}.json").read_text(encoding="utf-8"))


QLF = ejemplo("juego_que_le_falto_contenido")  # faltan «fecha» y «medio»
TERM = ejemplo("juego_termometro_contenido")
FILA = ejemplo("juego_la_fila_contenido")  # llegan: joven, gestante (P), senora (P), senor, perro (P)
AHORA = datetime(2026, 12, 12, 15, tzinfo=UTC)


# ¿Qué le faltó? -----------------------------------------------------------------------------------


def test_que_le_falto_perfecto_si_marca_justo_lo_que_falta():
    cal = calificar_que_le_falto(QLF, ["medio", "fecha"])
    assert cal.detalle["perfecto"] is True
    assert (cal.aciertos, cal.total) == (5, 5)
    assert cal.por_habilidad == {"empatia": [True], "gestion_peticiones": [True, True, True], "lenguaje_claro": [True]}


def test_que_le_falto_cada_opcion_es_un_elemento_que_alimenta_su_habilidad():
    cal = calificar_que_le_falto(QLF, ["fecha", "quien"])  # olvida «medio» y marca algo que sí estaba
    por_id = {o["id"]: o for o in cal.detalle["opciones"]}
    assert (por_id["fecha"]["acierto"], por_id["medio"]["acierto"], por_id["quien"]["acierto"]) == (True, False, False)
    assert por_id["emocion"]["acierto"] and not por_id["emocion"]["marcada"]
    assert cal.por_habilidad["gestion_peticiones"] == [True, False, False]
    assert (cal.aciertos, cal.total, cal.detalle["perfecto"]) == (3, 5, False)


def test_que_le_falto_sin_marcar_nada_acierta_solo_lo_que_no_faltaba():
    cal = calificar_que_le_falto(QLF, [])
    assert (cal.aciertos, cal.total) == (3, 5)


def test_que_le_falto_rechaza_opciones_que_no_existen():
    with pytest.raises(RespuestaInvalida):
        calificar_que_le_falto(QLF, ["fecha", "inventada"])


def test_que_le_falto_trae_explicacion_respuesta_mejorada_y_citas():
    cal = calificar_que_le_falto(QLF, ["fecha"])
    assert cal.detalle["explicacion"] == QLF["explicacion"]
    assert cal.detalle["respuesta_mejorada"] == QLF["respuesta_mejorada"]
    assert cal.detalle["fuentes"] == QLF["fuentes"]


# Termómetro ---------------------------------------------------------------------------------------


def test_termometro_el_mejor_camino_gana():
    cal = calificar_termometro(TERM, ["a", "a", "a"])  # t1 → t2-mejor → t3-mejor → fin-bien
    d = cal.detalle
    assert [p["nodo"] for p in d["recorrido"]] == ["t1", "t2-mejor", "t3-mejor"]
    assert d["animo_final"] == 15 + 25 + 20 + 20 and d["gano"] is True
    assert d["final"].startswith("Listo, así sí")
    assert all(p["acierto"] and p["mejor"] is None for p in d["recorrido"])
    assert cal.por_habilidad == {"empatia": [True], "manejo_conflicto": [True, True]}


def test_termometro_el_animo_se_queda_entre_0_y_100():
    cal = calificar_termometro(TERM, ["b", "b", "b"])  # 15 − 25 − 25 − 20: no baja de 0
    assert [p["animo"] for p in cal.detalle["recorrido"]] == [0, 0, 0]
    assert cal.detalle["animo_final"] == 0 and cal.detalle["gano"] is False
    alto = copy.deepcopy(TERM) | {"animo_inicial": 95}
    assert calificar_termometro(alto, ["a", "a", "a"]).detalle["animo_final"] == 100


def test_termometro_cada_decision_trae_su_retro_su_cita_y_la_mejor_si_fallo():
    cal = calificar_termometro(TERM, ["c", "a", "a"])  # tibia, luego se recupera
    primero = cal.detalle["recorrido"][0]
    assert primero["acierto"] is False and primero["elegida"]["efecto"] == 0
    assert primero["mejor"]["texto"].startswith("Entiendo su molestia")
    assert primero["fuente"]["tipo"] == "manual" and primero["fuente"]["texto"]
    assert primero["habilidad"] == "empatia"
    assert cal.detalle["animo_final"] == 15 + 0 + 20 + 20 and cal.detalle["gano"] is False  # 55, no llega a 70


@pytest.mark.parametrize("elegidas", [["a", "a"], ["a", "a", "a", "a"], ["z"], ["a", "x", "a"]])
def test_termometro_rechaza_caminos_que_no_terminan_o_no_existen(elegidas):
    with pytest.raises(RespuestaInvalida):
        calificar_termometro(TERM, elegidas)


def test_termometro_una_opcion_que_baja_no_es_acierto_aunque_sea_la_mejor():
    malo = copy.deepcopy(TERM)
    for o in malo["nodos"][0]["opciones"]:
        o["efecto"] = -5
    assert calificar_termometro(malo, ["a", "a", "a"]).detalle["recorrido"][0]["acierto"] is False


# La fila ------------------------------------------------------------------------------------------


def test_la_fila_orden_correcto_prioritarias_y_luego_turno_regular_por_llegada():
    assert orden_correcto(FILA) == ["gestante", "senora", "perro", "joven", "senor"]


def test_la_fila_entre_prioritarias_cualquier_orden_vale():
    cal = calificar_la_fila(FILA, ["perro", "gestante", "senora", "joven", "senor"])
    assert (cal.aciertos, cal.total) == (5, 5)
    assert cal.por_habilidad == {"atencion_diferencial": [True, True, True], "protocolos_atencion": [True, True]}


def test_la_fila_califica_cada_persona_en_su_puesto():
    cal = calificar_la_fila(FILA, ["gestante", "senora", "joven", "perro", "senor"])  # el joven se coló
    por_id = {p["id"]: p for p in cal.detalle["personas"]}
    assert por_id["joven"]["acierto"] is False and por_id["perro"]["acierto"] is False
    assert por_id["senor"]["acierto"] is True and por_id["gestante"]["acierto"] is True
    assert [p["posicion"] for p in cal.detalle["personas"]] == [1, 2, 3, 4, 5]
    assert (cal.aciertos, cal.total) == (3, 5)


def test_la_fila_el_turno_regular_va_por_orden_de_llegada():
    cal = calificar_la_fila(FILA, ["gestante", "senora", "perro", "senor", "joven"])
    assert {p["id"]: p["acierto"] for p in cal.detalle["personas"]} == {
        "gestante": True, "senora": True, "perro": True, "senor": False, "joven": False}


@pytest.mark.parametrize("orden", [["gestante", "senora", "perro", "joven"], ["gestante", "gestante", "senora", "perro", "joven"],
                                   ["gestante", "senora", "perro", "joven", "otro"]])
def test_la_fila_exige_a_todas_las_personas_una_vez(orden):
    with pytest.raises(RespuestaInvalida):
        calificar_la_fila(FILA, orden)


# Lo que ve el usuario y el contrato --------------------------------------------------------------


@pytest.mark.parametrize("juego,item", [("que_le_falto", QLF), ("termometro", TERM), ("la_fila", FILA)])
def test_la_vista_publica_cumple_el_contrato_y_no_revela_la_respuesta(juego, item):
    vista = cumple(f"juego_{juego}", vista_publica(juego, item))

    def llaves(x):
        if isinstance(x, dict):
            return set(x) | {k for v in x.values() for k in llaves(v)}
        return {k for v in x for k in llaves(v)} if isinstance(x, list) else set()

    secretos = {"falta", "criterio", "habilidad", "prioritaria", "retro", "motivo", "fuente", "fuentes", "explicacion",
                "respuesta_mejorada", "regla", "estado", "dificultad_b", "semilla_id", "modelo"}
    assert not llaves(vista) & secretos
    assert vista == ejemplo(f"juego_{juego}")


@pytest.mark.parametrize("juego,item", [("que_le_falto", QLF), ("termometro", TERM), ("la_fila", FILA)])
def test_el_resultado_de_ejemplo_sale_de_calificar_la_respuesta_de_ejemplo(juego, item):
    entrada = ejemplo(f"juego_{juego}_respuesta")
    resultado = ejemplo(f"juego_{juego}_resultado")
    cal = CALIFICADORES[juego](item, entrada)
    assert {k: resultado[k] for k in cal.detalle} == cal.detalle
    assert (resultado["aciertos"], resultado["total"]) == (cal.aciertos, cal.total)
    assert {h["id"]: (h["aciertos"], h["total"]) for h in resultado["habilidades"]} == {
        h: (sum(v), len(v)) for h, v in cal.por_habilidad.items()}


# Selector -----------------------------------------------------------------------------------------

ITEMS = [
    ItemCandidato("qlf-001", ("empatia",), -1.0),
    ItemCandidato("qlf-002", ("empatia", "gestion_peticiones"), 0.85),
    ItemCandidato("qlf-003", ("gestion_peticiones",), 0.8),
    ItemCandidato("qlf-004", ("lenguaje_claro",), 0.0),
]


def test_sin_habilidad_elige_la_que_menos_domina_y_el_caso_mas_cerca_de_07():
    estados = {"empatia": EstadoHabilidad(0.8), "gestion_peticiones": EstadoHabilidad(0.2), "lenguaje_claro": EstadoHabilidad(0.5)}
    assert habilidad_foco(ITEMS, estados) == "gestion_peticiones"
    # theta 0: p_acierto(0, 0.85) = 0.30 y p_acierto(0, 0.8) = 0.31 → el más cercano a 0.7 es qlf-003
    assert elegir_item(ITEMS, estados, {}, AHORA, es_demo=False) == "qlf-003"


def test_con_habilidad_filtra_los_que_la_entrenan():
    assert elegir_item(ITEMS, {}, {}, AHORA, es_demo=False, habilidad="lenguaje_claro") == "qlf-004"
    # theta 0 en empatía: p_acierto(0, -1) = 0.73 (qlf-001) le gana a 0.30 (qlf-002)
    assert elegir_item(ITEMS, {}, {}, AHORA, es_demo=False, habilidad="empatia") == "qlf-001"


def test_una_habilidad_que_ningun_caso_entrena_cae_en_todos():
    assert elegir_item(ITEMS, {}, {}, AHORA, es_demo=False, habilidad="autocuidado") in {i.id for i in ITEMS}


def test_no_repite_en_7_dias_salvo_la_cuenta_demo():
    vistos = {i.id: AHORA - timedelta(days=2) for i in ITEMS}
    assert elegir_item(ITEMS, {}, vistos, AHORA, es_demo=False) is None
    vistos["qlf-002"] = AHORA - timedelta(days=3)
    assert elegir_item(ITEMS, {}, vistos, AHORA, es_demo=True) == "qlf-002"  # la demo repite el más antiguo
    vistos["qlf-004"] = AHORA - timedelta(days=8)
    assert elegir_item(ITEMS, {}, vistos, AHORA, es_demo=False) == "qlf-004"


def test_sin_casos_no_hay_nada_que_elegir():
    assert elegir_item([], {}, {}, AHORA, es_demo=True) is None

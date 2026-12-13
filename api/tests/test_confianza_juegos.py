"""Juegos de confianza sin base: forma de cada decisión, pago, rondas y emparejamiento (HAC-28 a HAC-31)."""

import random
import uuid
from datetime import UTC, date, datetime, timedelta

import pytest

from app.confianza.emparejamiento import Jugada, elegir_contrapartes, tipo_de_contraparte
from app.confianza.juegos import (
    JUEGOS,
    RECIBIDOS,
    DecisionInvalida,
    decision_sintetica,
    explicar,
    pagar,
    validar_decision,
)
from app.confianza.rondas import calcular_rondas, lista_para_pagar, resultado_desde

TABLA_TERCIO = {str(r): r // 3 for r in RECIBIDOS}  # devuelve un tercio de lo que le llega


def confianza(envia: int, devuelve: dict[str, int] | None = None) -> dict:
    return {"envia": envia, "devuelve": devuelve or TABLA_TERCIO}


# Forma de cada decisión ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "juego, decision",
    [
        ("dictador", {"da": 0}),
        ("dictador", {"da": 10}),
        ("ultimatum", {"oferta": 5, "minimo_aceptable": 0}),
        ("confianza", confianza(10, {str(r): r for r in RECIBIDOS})),  # devolverlo todo vale
        ("confianza", confianza(0, {str(r): 0 for r in RECIBIDOS})),
        ("bienes_publicos", {"aporta": 7}),
    ],
)
def test_decisiones_validas(juego, decision):
    assert validar_decision(juego, decision) == decision


@pytest.mark.parametrize(
    "juego, decision",
    [
        ("dictador", {"da": 11}),
        ("dictador", {"da": -1}),
        ("dictador", {"da": 4.5}),
        ("dictador", {"da": "4"}),  # sin conversiones: un texto no es una ficha
        ("dictador", {"da": True}),
        ("dictador", {"da": 4, "extra": 1}),
        ("dictador", {}),
        ("ultimatum", {"oferta": 5}),
        ("ultimatum", {"oferta": 5, "minimo_aceptable": 12}),
        ("confianza", {"envia": 5}),
        ("confianza", confianza(5, {**TABLA_TERCIO, "3": 4})),  # devolver más de lo que llega
        ("confianza", confianza(5, {k: v for k, v in TABLA_TERCIO.items() if k != "30"})),  # falta un monto
        ("confianza", confianza(5, {**TABLA_TERCIO, "33": 1})),
        ("bienes_publicos", {"aporta": 20}),
        ("otro_juego", {"da": 1}),
    ],
)
def test_decisiones_invalidas(juego, decision):
    with pytest.raises(DecisionInvalida):
        validar_decision(juego, decision)


def test_la_tabla_de_confianza_queda_en_orden():
    desordenada = dict(reversed(list(TABLA_TERCIO.items())))
    assert list(validar_decision("confianza", confianza(3, desordenada))["devuelve"]) == [str(r) for r in RECIBIDOS]


# Pago ---------------------------------------------------------------------------------------------


def test_dictador_se_queda_lo_que_no_dio_y_recibe_lo_que_le_dieron():
    fichas, detalle = pagar("dictador", {"da": 4}, [{"da": 3}])
    assert fichas == 6 + 3
    assert detalle == {"como_quien_da": {"diste": 4, "te_quedaste": 6}, "como_quien_recibe": {"recibiste": 3}}


@pytest.mark.parametrize(
    "propia, otra, propone, responde",
    [
        # Las dos ofertas llegan al mínimo del otro: los dos aceptan.
        ({"oferta": 4, "minimo_aceptable": 3}, {"oferta": 5, "minimo_aceptable": 4}, 6, 5),
        # La oferta propia (2) no llega al mínimo del colega (3): esa parte queda en 0.
        ({"oferta": 2, "minimo_aceptable": 3}, {"oferta": 5, "minimo_aceptable": 3}, 0, 5),
        # Le ofrecen 2 y su mínimo es 3: rechaza y esa parte queda en 0.
        ({"oferta": 5, "minimo_aceptable": 3}, {"oferta": 2, "minimo_aceptable": 0}, 5, 0),
        # Ofrecer exactamente el mínimo cuenta como aceptada.
        ({"oferta": 3, "minimo_aceptable": 0}, {"oferta": 0, "minimo_aceptable": 3}, 7, 0),
    ],
)
def test_ultimatum(propia, otra, propone, responde):
    fichas, detalle = pagar("ultimatum", propia, [otra])
    assert detalle["como_quien_propone"]["ganaste"] == propone
    assert detalle["como_quien_responde"]["ganaste"] == responde
    assert fichas == propone + responde
    assert detalle["como_quien_propone"]["aceptada"] is (propone > 0 or propia["oferta"] == 10)


def test_confianza_lo_enviado_se_triplica():
    propia = confianza(6)  # devuelve un tercio
    otra = confianza(5, {str(r): round(r * 0.4) for r in RECIBIDOS})
    fichas, detalle = pagar("confianza", propia, [otra])
    envia, recibe = detalle["como_quien_envia"], detalle["como_quien_recibe"]
    assert envia == {"enviaste": 6, "llego_triplicado": 18, "te_devolvieron": 7, "ganaste": 10 - 6 + 7}
    assert recibe == {"te_enviaron": 5, "recibiste_triplicado": 15, "devolviste": 5, "ganaste": 15 - 5}
    assert fichas == 11 + 10


def test_confianza_sin_enviar_no_hay_que_devolver():
    fichas, detalle = pagar("confianza", confianza(0), [confianza(0)])
    assert fichas == 10
    assert detalle["como_quien_envia"]["te_devolvieron"] == 0
    assert detalle["como_quien_recibe"]["devolviste"] == 0


@pytest.mark.parametrize(
    "aporta, otros, se_logro, a_cada_uno, ganaste",
    [
        (5, [5, 5, 5], True, 10, 15),  # 20: llega justo; fondo 40, 10 a cada uno
        (6, [7, 5, 3], True, 11, 15),  # 21: fondo 42, 10,5 → 11 (a favor de cada uno)
        (2, [7, 5, 3], False, 0, 8),  # 17: no llega; se pierde lo aportado
        (0, [10, 10, 10], True, 15, 25),  # quien no aporta igual recibe su parte
        (10, [0, 0, 0], False, 0, 0),
    ],
)
def test_bienes_publicos(aporta, otros, se_logro, a_cada_uno, ganaste):
    fichas, detalle = pagar("bienes_publicos", {"aporta": aporta}, [{"aporta": o} for o in otros])
    assert detalle["se_logro"] is se_logro
    assert detalle["a_cada_uno"] == a_cada_uno
    assert detalle["total"] == aporta + sum(otros)
    assert detalle["fondo"] == (2 * detalle["total"] if se_logro else 0)
    assert detalle["aportes_otros"] == sorted(otros, reverse=True)
    assert fichas == ganaste == detalle["ganaste"]


def test_cada_juego_pide_sus_contrapartes():
    with pytest.raises(ValueError):
        pagar("bienes_publicos", {"aporta": 3}, [{"aporta": 3}])
    with pytest.raises(ValueError):
        pagar("dictador", {"da": 3}, [{"da": 3}, {"da": 4}])


@pytest.mark.parametrize("juego", JUEGOS)
def test_la_explicacion_es_corta_y_las_fichas_nunca_son_negativas(juego):
    rng = random.Random(7)
    for _ in range(200):
        propia = decision_sintetica(juego, rng)
        otras = [decision_sintetica(juego, rng) for _ in range(3 if juego == "bienes_publicos" else 1)]
        assert validar_decision(juego, propia) == propia  # el respaldo sintético cumple la forma
        fichas, detalle = pagar(juego, propia, otras)
        assert 0 <= fichas <= 60
        texto = explicar(juego, detalle)
        assert 0 < len(texto) <= 220 and "<" not in texto


def test_explicaciones():
    assert explicar("dictador", pagar("dictador", {"da": 1}, [{"da": 0}])[1]) == (
        "Diste 1 ficha y te quedaste con 9. Tu colega te dio 0 fichas."
    )
    _, detalle = pagar("bienes_publicos", {"aporta": 2}, [{"aporta": 7}, {"aporta": 5}, {"aporta": 3}])
    assert "no llegaron a 20" in explicar("bienes_publicos", detalle)
    _, detalle = pagar("ultimatum", {"oferta": 1, "minimo_aceptable": 6}, [{"oferta": 5, "minimo_aceptable": 3}])
    assert explicar("ultimatum", detalle) == (
        "Ofreciste 1 ficha y tu colega no aceptó: nadie ganó en esa parte. "
        "Te ofrecieron 5, menos de tu mínimo (6), y no aceptaste."
    )


# Rondas -------------------------------------------------------------------------------------------

TODOS = set(JUEGOS)
BASE = date(2026, 12, 12)


def _estados(fecha_base, hechos, hoy, es_demo=False):
    rondas, disponible = calcular_rondas(fecha_base, hechos, hoy, es_demo)
    return {r.ronda: (r.estado, r.abre) for r in rondas}, disponible


def test_sin_linea_base_solo_la_base():
    estados, disponible = _estados(None, {}, BASE)
    assert disponible == "base"
    assert estados == {"base": ("abierta", None), "semana4": ("proxima", None), "semana8": ("proxima", None)}


def test_semana4_y_semana8_abren_a_los_28_y_56_dias():
    estados, disponible = _estados(BASE, {"base": TODOS}, BASE + timedelta(days=27))
    assert disponible is None
    assert estados["base"][0] == "completa"
    assert estados["semana4"] == ("proxima", date(2027, 1, 9))
    assert estados["semana8"] == ("proxima", date(2027, 2, 6))

    estados, disponible = _estados(BASE, {"base": TODOS}, BASE + timedelta(days=28))
    assert disponible == "semana4" and estados["semana4"][0] == "abierta"

    estados, disponible = _estados(BASE, {"base": TODOS, "semana4": {"dictador"}}, BASE + timedelta(days=56))
    assert disponible == "semana8"
    assert estados["semana4"][0] == "cerrada"  # quedaron juegos sin jugar
    assert estados["semana8"][0] == "abierta"


def test_la_base_sigue_abierta_hasta_la_semana4():
    estados, disponible = _estados(BASE, {"base": {"dictador"}}, BASE + timedelta(days=3))
    assert disponible == "base" and estados["base"][0] == "abierta"


def test_la_demo_tiene_todo_abierto():
    estados, disponible = _estados(BASE, {"base": TODOS}, BASE, es_demo=True)
    assert disponible == "semana4"
    assert estados == {"base": ("completa", None), "semana4": ("abierta", None), "semana8": ("abierta", None)}
    _, disponible = _estados(BASE, {r: TODOS for r in ("base", "semana4", "semana8")}, BASE, es_demo=True)
    assert disponible == "base"  # todo jugado: vuelve a empezar


def test_el_resultado_se_ve_al_dia_siguiente_en_bogota():
    # 23:30 del 12 en Bogotá es 04:30 del 13 en UTC: el día que cuenta es el de Bogotá.
    decidido = datetime(2026, 12, 13, 4, 30, tzinfo=UTC)
    assert resultado_desde(decidido, es_demo=False) == date(2026, 12, 13)
    assert not lista_para_pagar(decidido, datetime(2026, 12, 13, 4, 59, tzinfo=UTC), es_demo=False)
    assert lista_para_pagar(decidido, datetime(2026, 12, 13, 5, 0, tzinfo=UTC), es_demo=False)
    assert lista_para_pagar(decidido, decidido, es_demo=True)
    assert resultado_desde(decidido, es_demo=True) == date(2026, 12, 12)


# Emparejamiento -----------------------------------------------------------------------------------

ENTIDAD_A, ENTIDAD_B, ENTIDAD_C = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()


def jugada(id_, entidad=ENTIDAD_B, juego="dictador", ronda="base", sintetico=False, pagada=False, lista=True,
           es_demo=False, servidor=None, decision=None) -> Jugada:
    return Jugada(id_, servidor or uuid.uuid4(), entidad, ronda, juego, decision or {"da": id_ % 11},
                  sintetico, pagada=pagada, lista=lista, es_demo=es_demo)


def test_prefiere_colegas_pendientes_y_los_paga_en_los_dos_sentidos():
    propia = jugada(1, ENTIDAD_A)
    candidatas = [propia, jugada(2, sintetico=True), jugada(3, pagada=True), jugada(4)]
    e = elegir_contrapartes(propia, candidatas)
    assert [c.id for c in e.contrapartes] == [4]
    assert e.mutuas == e.contrapartes
    assert tipo_de_contraparte(e.contrapartes) == "colega"


def test_luego_colegas_ya_pagados_y_luego_sinteticos():
    propia = jugada(1, ENTIDAD_A)
    e = elegir_contrapartes(propia, [propia, jugada(2, sintetico=True), jugada(3, pagada=True)])
    assert [c.id for c in e.contrapartes] == [3] and e.mutuas == []
    e = elegir_contrapartes(propia, [propia, jugada(2, sintetico=True)])
    assert [c.id for c in e.contrapartes] == [2]
    assert tipo_de_contraparte(e.contrapartes) == "sintetico"


def test_nunca_consigo_mismo_ni_con_su_entidad_ni_con_la_demo_ni_otra_ronda():
    servidor = uuid.uuid4()
    propia = jugada(1, ENTIDAD_A, servidor=servidor)
    candidatas = [
        propia,
        jugada(2, ENTIDAD_A),  # misma entidad
        jugada(3, ENTIDAD_C, servidor=servidor),  # la misma persona en otra decisión
        jugada(4, es_demo=True),  # la cuenta demo no es contraparte de nadie
        jugada(5, ronda="semana4"),  # otra ronda
        jugada(6, juego="ultimatum", decision={"oferta": 1, "minimo_aceptable": 1}),
    ]
    e = elegir_contrapartes(propia, candidatas)
    assert len(e.contrapartes) == 1
    c = e.contrapartes[0]
    assert c.id is None and c.sintetico  # respaldo generado
    assert validar_decision("dictador", c.decision) == c.decision


def test_sin_entidad_conocida_cuenta_como_otra():
    propia = jugada(1, None)
    e = elegir_contrapartes(propia, [propia, jugada(2, ENTIDAD_A)])
    assert [c.id for c in e.contrapartes] == [2]


def test_bienes_publicos_arma_grupos_de_4_y_completa_con_sinteticos():
    def bienes(id_, **kw):
        return jugada(id_, juego="bienes_publicos", decision={"aporta": 5}, **kw)

    propia = bienes(1, entidad=ENTIDAD_A)
    candidatas = [propia, bienes(2), bienes(3, pagada=True), bienes(4, sintetico=True)]
    e = elegir_contrapartes(propia, candidatas)
    assert [c.id for c in e.contrapartes] == [2, 3, 4]  # pendiente, pagada, sintética
    assert [c.id for c in e.mutuas] == [2]
    assert tipo_de_contraparte(e.contrapartes) == "mixto"

    e = elegir_contrapartes(propia, [propia])
    assert len(e.contrapartes) == 3 and all(c.sintetico and c.id is None for c in e.contrapartes)


def test_un_grupo_no_repite_persona():
    servidor = uuid.uuid4()
    propia = jugada(1, ENTIDAD_A, juego="bienes_publicos", decision={"aporta": 1})
    mismas = [jugada(i, juego="bienes_publicos", sintetico=True, servidor=servidor, ronda=r, decision={"aporta": 2})
              for i, r in ((2, "base"), (3, "semana4"), (4, "semana8"))]
    e = elegir_contrapartes(propia, [propia, *mismas])
    assert sum(c.servidor_id == servidor for c in e.contrapartes) == 1


def test_la_demo_no_paga_a_nadie_en_los_dos_sentidos():
    propia = jugada(1, ENTIDAD_A, es_demo=True)
    e = elegir_contrapartes(propia, [propia, jugada(2)])
    assert [c.id for c in e.contrapartes] == [2] and e.mutuas == []


def test_no_toma_como_mutua_una_decision_que_aun_no_esta_lista_ni_una_ya_ocupada():
    propia = jugada(1, ENTIDAD_A)
    e = elegir_contrapartes(propia, [propia, jugada(2, lista=False)])
    assert [c.id for c in e.contrapartes] == [2] and e.mutuas == []
    e = elegir_contrapartes(propia, [propia, jugada(2)], ocupadas={2})
    assert e.mutuas == []


def test_el_mismo_calculo_da_lo_mismo():
    propia = jugada(1, ENTIDAD_A)
    candidatas = [propia, *(jugada(i, sintetico=True) for i in range(2, 30))]
    primera = elegir_contrapartes(propia, candidatas)
    assert all(elegir_contrapartes(propia, list(reversed(candidatas))) == primera for _ in range(5))
    # Con otra semilla, otra contraparte: las decisiones se reparten entre los sintéticos.
    elegidas = {elegir_contrapartes(jugada(i, ENTIDAD_A), candidatas).contrapartes[0].id for i in range(100, 140)}
    assert len(elegidas) > 5

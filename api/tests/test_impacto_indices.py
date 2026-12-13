"""Índices de conducta prosocial (HAC-33, SPEC §8.5), con números hechos a mano."""

import pytest

from app.impacto.indices import MONTOS_RECIBIDOS, confiabilidad, indices_de

TERCIO = {str(k): k // 3 for k in MONTOS_RECIBIDOS}  # devuelve un tercio de cada monto: 1 de 3, 2 de 6, ...

COMPLETO = {
    "dictador": {"da": 3},
    "ultimatum": {"oferta": 4, "minimo_aceptable": 2},
    "confianza": {"envia": 6, "devuelve": TERCIO},
    "bienes_publicos": {"aporta": 5},
}


def test_los_montos_de_la_tabla_de_estrategia_son_lo_enviado_por_tres():
    assert MONTOS_RECIBIDOS == (3, 6, 9, 12, 15, 18, 21, 24, 27, 30)


def test_indices_de_una_persona_con_los_cuatro_juegos():
    i = indices_de(COMPLETO)
    assert i.confianza == pytest.approx(0.6)  # 6 / 10
    assert i.generosidad == pytest.approx(0.3)  # 3 / 10
    assert i.confianza_neta == pytest.approx(0.3)  # 0,6 - 0,3
    assert i.equidad == pytest.approx(0.4)  # 4 / 10
    assert i.minimo_aceptable == pytest.approx(0.2)  # 2 / 10
    assert i.cooperacion == pytest.approx(0.5)  # 5 / 10
    assert i.confiabilidad == pytest.approx(1 / 3)  # devuelve un tercio de lo que recibe, siempre
    # (0,3 + 0,4 + 1/3 + 0,5) / 4 = 1,5333 / 4
    assert i.prosocialidad == pytest.approx(0.383333, abs=1e-6)


def test_confiabilidad_es_el_promedio_de_devuelto_sobre_lo_recibido():
    # Nada en nueve montos y la mitad de 30: (0 × 9 + 15/30) / 10 = 0,05.
    tabla = {str(k): 0 for k in MONTOS_RECIBIDOS} | {"30": 15}
    assert confiabilidad({"envia": 0, "devuelve": tabla}) == pytest.approx(0.05)
    # Devolver todo lo recibido es 1; no devolver nada, 0.
    assert confiabilidad({"devuelve": {str(k): k for k in MONTOS_RECIBIDOS}}) == pytest.approx(1)
    assert confiabilidad({"devuelve": {str(k): 0 for k in MONTOS_RECIBIDOS}}) == 0


def test_confiabilidad_acepta_el_formato_viejo_del_spec():
    # SPEC §6: devuelve_por_recibido con algunos montos. (1/3 + 2/6 + 3/9 + 6/15 + 12/30) / 5 = 1,8 / 5.
    viejo = {"envia": 5, "devuelve_por_recibido": {"3": 1, "6": 2, "9": 3, "15": 6, "30": 12}}
    assert confiabilidad(viejo) == pytest.approx(0.36)


def test_confiabilidad_ignora_montos_y_valores_invalidos():
    tabla = {"3": 3, "4": 1, "6": 7, "9": -1, "12": "6", "15": True, "x": 2}
    assert confiabilidad({"devuelve": tabla}) == pytest.approx(1.0)  # solo cuenta 3 de 3
    assert confiabilidad({"devuelve": {"4": 1}}) is None
    assert confiabilidad({"envia": 5}) is None
    assert confiabilidad(None) is None


def test_sin_un_juego_sus_indices_y_la_prosocialidad_quedan_en_none():
    sin_bienes = {k: v for k, v in COMPLETO.items() if k != "bienes_publicos"}
    i = indices_de(sin_bienes)
    assert i.cooperacion is None and i.prosocialidad is None
    assert i.confianza_neta == pytest.approx(0.3)
    solo_confianza = indices_de({"confianza": {"envia": 10, "devuelve": TERCIO}})
    assert solo_confianza.confianza == 1.0 and solo_confianza.confianza_neta is None
    assert indices_de({}).como_dict() == dict.fromkeys(
        ("confianza", "confiabilidad", "generosidad", "confianza_neta", "equidad", "minimo_aceptable",
         "cooperacion", "prosocialidad")
    )


@pytest.mark.parametrize("malo", [11, -1, "3", True, None, 2.5e9, float("nan")])
def test_fichas_fuera_de_0_a_10_no_cuentan(malo):
    assert indices_de({"dictador": {"da": malo}}).generosidad is None


def test_confianza_neta_puede_ser_negativa():
    # Envía 2 y regala 7 en el dictador: confía menos de lo que es generoso.
    i = indices_de({"confianza": {"envia": 2, "devuelve": TERCIO}, "dictador": {"da": 7}})
    assert i.confianza_neta == pytest.approx(-0.5)

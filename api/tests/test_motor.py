"""Motor adaptativo (HAC-25): BKT y Elo con los valores del SPEC §8, y la configuración de los repasos."""

import math
import struct

import pytest
from pydantic import ValidationError

from app.db import modelos
from app.motor import bkt, elo
from app.motor.bkt import actualizar_bkt, es_acierto, nivel, para_guardar
from app.motor.config import DIAS_REPASO, ConfigMotor, config_motor, leer_dias
from app.motor.elo import actualizar_elo, p_acierto

# BKT (SPEC §8.1) ------------------------------------------------------------------------------


def test_parametros_bkt_del_spec():
    assert (bkt.P_L0, bkt.T, bkt.G, bkt.S) == (0.30, 0.15, 0.20, 0.10)
    assert bkt.UMBRAL_DOMINIO == 0.95 and bkt.UMBRAL_EN_CAMINO == 0.60 and bkt.UMBRAL_ACIERTO == 0.7
    assert modelos.P_L0 == bkt.P_L0  # el valor por defecto de dominio.p_dominio


def test_bkt_prueba_obligatoria_del_spec():
    """Desde p = 0,30: acierto, fallo, acierto, acierto, acierto da 0,71, 0,35, 0,75, 0,94, 0,99."""
    p, valores = 0.30, []
    for acierto in (True, False, True, True, True):
        p = actualizar_bkt(p, acierto)
        valores.append(round(p, 2))
    assert valores == [0.71, 0.35, 0.75, 0.94, 0.99]


def test_bkt_formula_paso_a_paso():
    post = 0.30 * 0.9 / (0.30 * 0.9 + 0.70 * 0.2)
    assert actualizar_bkt(0.30, True) == pytest.approx(post + (1 - post) * 0.15)
    post = 0.30 * 0.1 / (0.30 * 0.1 + 0.70 * 0.8)
    assert actualizar_bkt(0.30, False) == pytest.approx(post + (1 - post) * 0.15)


def test_bkt_incierto_mueve_la_mitad():
    post = 0.30 * 0.9 / (0.30 * 0.9 + 0.70 * 0.2)
    medio = (0.30 + post) / 2
    assert actualizar_bkt(0.30, True, incierto=True) == pytest.approx(medio + (1 - medio) * 0.15)
    assert actualizar_bkt(0.30, False) < actualizar_bkt(0.30, False, incierto=True) < actualizar_bkt(0.30, True,
                                                                                                    incierto=True)
    assert actualizar_bkt(0.30, True, incierto=True) < actualizar_bkt(0.30, True)


def test_bkt_parametros_propios():
    assert actualizar_bkt(0.5, True, T=0, G=0.5, S=0.5) == pytest.approx(0.5)


@pytest.mark.parametrize(
    ("p", "esperado"),
    [(0.0, "aprendiendo"), (0.30, "aprendiendo"), (0.5999, "aprendiendo"), (0.60, "en_camino"),
     (0.9499, "en_camino"), (0.95, "dominada"), (0.9999, "dominada")],
)
def test_nivel(p, esperado):
    assert nivel(p) == esperado


@pytest.mark.parametrize(("puntaje", "acierto"), [(0, False), (0.5, False), (0.69, False), (0.7, True), (1, True)])
def test_acierto_para_el_motor_es_07_o_mas(puntaje, acierto):
    assert es_acierto(puntaje) is acierto


def _real(x: float) -> float:
    """Lo que devuelve una columna `real` (float4) de Postgres."""
    return struct.unpack("f", struct.pack("f", x))[0]


@pytest.mark.parametrize("p", [0.95, 0.94995, 0.709766, 0.349, 0.30, 0.99999, 1.0])
def test_para_guardar_4_decimales_y_el_mismo_nivel_al_leer(p):
    guardado = para_guardar(p)
    assert guardado <= bkt.P_MAXIMA and guardado == round(guardado, 4)
    leido = round(_real(guardado), 4)  # así lo lee el repositorio
    assert leido == guardado and nivel(leido) == nivel(guardado)


def test_con_p_maxima_un_fallo_todavia_baja():
    assert actualizar_bkt(1.0, False) == 1.0  # por eso nunca se guarda 1 exacto
    assert para_guardar(actualizar_bkt(bkt.P_MAXIMA, False)) < bkt.P_MAXIMA


# Elo (SPEC §8.2) ------------------------------------------------------------------------------


def test_elo_prueba_obligatoria_del_spec():
    """Con theta = 0,4 y b = 1,2, P = 0,31; tras un acierto, theta = 0,61 y b = 0,99."""
    assert round(p_acierto(0.4, 1.2), 2) == 0.31
    theta, b = actualizar_elo(0.4, 1.2, True)
    assert (round(theta, 2), round(b, 2)) == (0.61, 0.99)


def test_elo_fallo_y_simetria():
    assert elo.K == 0.3
    p = p_acierto(0.4, 1.2)
    theta, b = actualizar_elo(0.4, 1.2, False)
    assert theta == pytest.approx(0.4 - 0.3 * p) and b == pytest.approx(1.2 + 0.3 * p)
    assert theta + b == pytest.approx(1.6)  # lo que gana uno lo pierde el otro
    assert p_acierto(0, 0) == 0.5
    assert p_acierto(0.4, 1.2) + p_acierto(1.2, 0.4) == pytest.approx(1)
    assert actualizar_elo(0, 0, True, K=1) == (0.5, -0.5)


def test_elo_formula_y_sin_desbordarse():
    for theta, b in [(0.4, 1.2), (2.0, -1.0), (-3.0, 0.5)]:
        assert p_acierto(theta, b) == pytest.approx(1 / (1 + math.exp(-(theta - b))))
    assert p_acierto(-1000, 0) == pytest.approx(0) and p_acierto(1000, 0) == pytest.approx(1)


# Configuración de los repasos ------------------------------------------------------------------


def test_dias_de_repaso_por_defecto(monkeypatch):
    monkeypatch.delenv("MOTOR_DIAS_REPASO", raising=False)
    assert DIAS_REPASO == (1, 3, 7, 90)
    assert ConfigMotor(_env_file=None).dias == (1, 3, 7, 90)


def test_dias_de_repaso_por_variable_de_entorno(monkeypatch):
    monkeypatch.setenv("MOTOR_DIAS_REPASO", " 7, 1,3,3 ")
    assert ConfigMotor(_env_file=None).dias == (1, 3, 7)
    config_motor.cache_clear()
    try:
        assert config_motor().dias == (1, 3, 7)
    finally:
        config_motor.cache_clear()


def test_habilidades_nuevas_por_dia(monkeypatch):
    monkeypatch.delenv("MOTOR_HABILIDADES_NUEVAS_POR_DIA", raising=False)
    assert ConfigMotor(_env_file=None).habilidades_nuevas_por_dia == 1
    monkeypatch.setenv("MOTOR_HABILIDADES_NUEVAS_POR_DIA", "2")
    assert ConfigMotor(_env_file=None).habilidades_nuevas_por_dia == 2
    for valor in ("0", "-1", "dos"):
        monkeypatch.setenv("MOTOR_HABILIDADES_NUEVAS_POR_DIA", valor)
        with pytest.raises(ValidationError):
            ConfigMotor(_env_file=None)


@pytest.mark.parametrize("valor", ["", "1,a", "0,3", "-1", "1.5", ",,"])
def test_dias_de_repaso_invalidos(monkeypatch, valor):
    with pytest.raises(ValueError):
        leer_dias(valor)
    monkeypatch.setenv("MOTOR_DIAS_REPASO", valor)
    with pytest.raises(ValidationError):
        ConfigMotor(_env_file=None)

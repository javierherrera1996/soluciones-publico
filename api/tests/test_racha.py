"""Racha (SPEC §7, §11): sube, se reinicia, no duplica y cambia de día a medianoche de Bogotá, no de UTC."""

from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from app.practica.racha import hoy_en_bogota, racha_tras_practicar, racha_visible

HOY = date(2026, 12, 12)
AYER = HOY - timedelta(days=1)
ANTEAYER = HOY - timedelta(days=2)


def test_sube_si_practico_ayer():
    assert racha_tras_practicar(4, AYER, HOY) == 5


def test_no_duplica_el_mismo_dia():
    assert racha_tras_practicar(5, HOY, HOY) == 5
    # Dos casos seguidos el mismo día: el primero suma, el segundo no.
    racha = racha_tras_practicar(4, AYER, HOY)
    assert racha_tras_practicar(racha, HOY, HOY) == 5


@pytest.mark.parametrize("ultima", [None, ANTEAYER, date(2026, 1, 1)])
def test_se_reinicia_en_1_si_nunca_practico_o_fue_anteayer_o_antes(ultima):
    assert racha_tras_practicar(7, ultima, HOY) == 1


def test_primera_practica_deja_la_racha_en_1():
    assert racha_tras_practicar(0, None, HOY) == 1


def test_ultima_practica_futura_cuenta_como_hoy():
    assert racha_tras_practicar(3, HOY + timedelta(days=1), HOY) == 3
    assert racha_tras_practicar(0, HOY, HOY) == 1  # dato inconsistente: practicó hoy, así que al menos 1


def test_cambio_de_mes_y_de_ano():
    assert racha_tras_practicar(2, date(2026, 12, 31), date(2027, 1, 1)) == 3
    assert racha_tras_practicar(2, date(2027, 2, 28), date(2027, 3, 1)) == 3


@pytest.mark.parametrize(
    ("ultima", "esperada"),
    [(None, 0), (HOY, 6), (AYER, 6), (ANTEAYER, 0), (date(2026, 1, 1), 0)],
)
def test_racha_visible(ultima, esperada):
    """Si la última práctica fue anteayer o antes, se muestra 0; si fue hoy o ayer, la guardada."""
    assert racha_visible(6 if ultima else 0, ultima, HOY) == esperada


def test_racha_visible_no_cambia_lo_guardado():
    guardada = {"racha": 9, "ultima_practica": ANTEAYER}
    assert racha_visible(guardada["racha"], guardada["ultima_practica"], HOY) == 0
    assert guardada == {"racha": 9, "ultima_practica": ANTEAYER}


# Medianoche de Bogotá (UTC-5, sin horario de verano) --------------------------------------


@pytest.mark.parametrize(
    ("instante", "dia"),
    [
        (datetime(2026, 12, 13, 4, 59, 59, tzinfo=UTC), date(2026, 12, 12)),  # 23:59:59 en Bogotá
        (datetime(2026, 12, 13, 5, 0, 0, tzinfo=UTC), date(2026, 12, 13)),  # 00:00 en Bogotá
        (datetime(2026, 12, 13, 0, 30, tzinfo=UTC), date(2026, 12, 12)),  # ya es 13 en UTC, aún 12 en Bogotá
        (datetime(2026, 6, 1, 4, 0, tzinfo=UTC), date(2026, 5, 31)),  # tampoco cambia en junio
        (datetime(2026, 12, 12, 23, 30, tzinfo=timezone(timedelta(hours=-5))), date(2026, 12, 12)),
        (datetime(2026, 12, 13, 1, 0, tzinfo=timezone(timedelta(hours=1))), date(2026, 12, 12)),  # Madrid
    ],
)
def test_hoy_en_bogota(instante, dia):
    assert hoy_en_bogota(instante) == dia


def test_hoy_en_bogota_exige_zona_horaria():
    with pytest.raises(ValueError):
        hoy_en_bogota(datetime(2026, 12, 12, 12, 0))


def test_hoy_en_bogota_sin_argumento_usa_el_reloj():
    antes = hoy_en_bogota(datetime.now(UTC))
    assert hoy_en_bogota() in (antes, antes + timedelta(days=1))


def _practicar(racha: int, ultima: date | None, instante: datetime) -> tuple[int, date]:
    hoy = hoy_en_bogota(instante)
    return racha_tras_practicar(racha, ultima, hoy), hoy


def test_cambio_de_dia_a_medianoche_de_bogota_y_no_de_utc():
    # 12-dic, 3 p. m. en Bogotá: primera práctica.
    racha, ultima = _practicar(0, None, datetime(2026, 12, 12, 20, 0, tzinfo=UTC))
    assert (racha, ultima) == (1, date(2026, 12, 12))
    # 12-dic, 9 p. m. en Bogotá (ya 13-dic en UTC): mismo día en Bogotá, no suma.
    racha, ultima = _practicar(racha, ultima, datetime(2026, 12, 13, 2, 0, tzinfo=UTC))
    assert (racha, ultima) == (1, date(2026, 12, 12))
    # 13-dic, 00:00 en Bogotá: día nuevo, suma.
    racha, ultima = _practicar(racha, ultima, datetime(2026, 12, 13, 5, 0, tzinfo=UTC))
    assert (racha, ultima) == (2, date(2026, 12, 13))
    # 14-dic, 11:59 p. m. en Bogotá (ya 15-dic en UTC): sigue siendo el día siguiente, suma.
    racha, ultima = _practicar(racha, ultima, datetime(2026, 12, 15, 4, 59, tzinfo=UTC))
    assert (racha, ultima) == (3, date(2026, 12, 14))
    # 16-dic en Bogotá: se saltó el 15, vuelve a 1.
    racha, ultima = _practicar(racha, ultima, datetime(2026, 12, 16, 15, 0, tzinfo=UTC))
    assert (racha, ultima) == (1, date(2026, 12, 16))


def test_sin_base_de_zonas_horarias_usa_utc_menos_5(monkeypatch):
    from app.practica import racha

    def sin_base(_: str):
        raise racha.ZoneInfoNotFoundError("sin tzdata")

    monkeypatch.setattr(racha, "ZoneInfo", sin_base)
    zona = racha._zona_bogota()
    assert zona.utcoffset(None) == timedelta(hours=-5)
    monkeypatch.setattr(racha, "ZONA_BOGOTA", zona)
    assert hoy_en_bogota(datetime(2026, 12, 13, 4, 59, tzinfo=UTC)) == date(2026, 12, 12)
    assert hoy_en_bogota(datetime(2026, 12, 13, 5, 0, tzinfo=UTC)) == date(2026, 12, 13)

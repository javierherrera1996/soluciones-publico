"""Reglas del despacho (HAC-26): qué aviso le toca a quién y a qué hora de Bogotá. Funciones puras."""

from datetime import UTC, date, datetime, timedelta
from uuid import UUID

import pytest

from app.notificaciones.despacho import (
    HORA_RACHA_EN_RIESGO,
    Candidato,
    aviso_racha,
    aviso_recordatorio,
    avisos_para,
    momento_en_bogota,
)

PERFIL = UUID("1f0c6c1e-7a52-4c1b-9d8e-2b6a1d3c4e5f")
HOY = date(2026, 12, 12)
AYER, ANTEAYER = HOY - timedelta(days=1), HOY - timedelta(days=2)


def a_las(hora: int, dia: date = HOY) -> datetime:
    """Esa hora en Bogotá (UTC-5), como instante en UTC."""
    return datetime(dia.year, dia.month, dia.day, hora, 30, tzinfo=UTC) + timedelta(hours=5)


def candidato(**cambios) -> Candidato:
    base = {"perfil_id": PERFIL, "racha": 0, "ultima_practica": None, "recordatorio_activo": True,
            "hora_recordatorio": 7, "push_activo": False, "recordatorio_hoy": False, "racha_hoy": False}
    return Candidato(**(base | cambios))


def tipos(c: Candidato, hora: int) -> list[str]:
    return [a.tipo for a in avisos_para(c, momento_en_bogota(a_las(hora)))]


def test_momento_en_bogota():
    m = momento_en_bogota(datetime(2026, 12, 13, 4, 30, tzinfo=UTC))  # 11:30 p. m. del 12 en Bogotá
    assert (m.hoy, m.hora, m.ayer, m.es_tarde) == (HOY, 23, AYER, True)
    assert m.inicio_del_dia == datetime(2026, 12, 12, 5, 0, tzinfo=UTC)
    m = momento_en_bogota(datetime(2026, 12, 13, 5, 0, tzinfo=UTC))  # medianoche: ya es el 13
    assert (m.hoy, m.hora, m.es_tarde) == (date(2026, 12, 13), 0, False)
    with pytest.raises(ValueError):
        momento_en_bogota(datetime(2026, 12, 12, 7))


# Recordatorio --------------------------------------------------------------------------------


def test_recordatorio_a_su_hora_si_no_ha_practicado():
    assert tipos(candidato(), 7) == ["recordatorio"]
    assert tipos(candidato(ultima_practica=AYER, racha=0), 7) == ["recordatorio"]


@pytest.mark.parametrize("hora", [6, 8, 19])
def test_recordatorio_solo_a_su_hora(hora):
    assert tipos(candidato(), hora) == []


@pytest.mark.parametrize("cambios", [
    {"ultima_practica": HOY},  # ya practicó hoy
    {"ultima_practica": HOY + timedelta(days=1)},  # relojes distintos: cuenta como hoy
    {"recordatorio_activo": False},
    {"hora_recordatorio": None},  # no eligió hora
    {"recordatorio_hoy": True},  # ya lo recibió hoy
])
def test_sin_recordatorio(cambios):
    assert tipos(candidato(**cambios), 7) == []


def test_recordatorio_a_medianoche():
    assert tipos(candidato(hora_recordatorio=0), 0) == ["recordatorio"]


# Racha en riesgo -----------------------------------------------------------------------------


@pytest.mark.parametrize("hora", range(HORA_RACHA_EN_RIESGO, 24))
def test_racha_en_riesgo_en_la_tarde(hora):
    c = candidato(racha=12, ultima_practica=AYER, hora_recordatorio=None)
    [aviso] = avisos_para(c, momento_en_bogota(a_las(hora)))
    assert aviso == aviso_racha(PERFIL, 12)
    assert aviso.titulo == "¡Tu racha de 12 días está en riesgo!" and aviso.url == "/inicio"


@pytest.mark.parametrize("hora", range(0, HORA_RACHA_EN_RIESGO))
def test_racha_no_se_avisa_antes_de_la_tarde(hora):
    assert tipos(candidato(racha=12, ultima_practica=AYER, hora_recordatorio=None), hora) == []


@pytest.mark.parametrize("cambios", [
    {"racha": 0, "ultima_practica": AYER},
    {"racha": 5, "ultima_practica": ANTEAYER},  # la racha ya se perdió
    {"racha": 5, "ultima_practica": None},
    {"racha": 5, "ultima_practica": HOY},  # ya practicó hoy
    {"racha": 5, "ultima_practica": AYER, "racha_hoy": True},  # ya se le avisó hoy
])
def test_sin_aviso_de_racha(cambios):
    assert tipos(candidato(hora_recordatorio=None, **cambios), 20) == []


def test_racha_de_un_dia_en_singular():
    assert aviso_racha(PERFIL, 1).titulo == "¡Tu racha de 1 día está en riesgo!"


def test_racha_no_depende_del_recordatorio():
    c = candidato(racha=3, ultima_practica=AYER, recordatorio_activo=False)
    assert tipos(c, 19) == ["racha_en_riesgo"]


def test_los_dos_avisos_a_la_misma_hora():
    c = candidato(racha=3, ultima_practica=AYER, hora_recordatorio=18)
    assert tipos(c, 18) == ["recordatorio", "racha_en_riesgo"]
    assert tipos(c.__class__(**(c.__dict__ | {"recordatorio_hoy": True})), 18) == ["racha_en_riesgo"]


def test_textos_caben_en_el_contrato():
    for aviso in (aviso_recordatorio(PERFIL), aviso_racha(PERFIL, 1), aviso_racha(PERFIL, 10_000)):
        assert 1 <= len(aviso.titulo) <= 120 and 1 <= len(aviso.cuerpo) <= 500
        assert aviso.url.startswith("/") and not aviso.url.startswith("//")

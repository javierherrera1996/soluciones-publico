"""Reglas del hábito (SPEC §7 y §7.1): XP, bonus de racha, racha, meta diaria, nivel y lectura de eventos."""

from datetime import UTC, date, datetime, timedelta

import pytest

from app.gamificacion.reglas import (
    Actividad,
    actividad_de_evento,
    bonus_racha,
    estado_habito,
    meta_diaria,
    nivel,
    racha,
    resumen_xp,
    semana_de,
    xp_por_actividad,
    xp_semana_de,
)

HOY = date(2026, 12, 12)  # sábado


def en(dia: date, hora: int = 10, minuto: int = 0) -> datetime:
    """Ese día a esa hora de Bogotá (UTC−5), como instante UTC."""
    return datetime(dia.year, dia.month, dia.day, hora + 5, minuto, tzinfo=UTC)


def juego(dia: date, nombre: str = "que_le_falto", momento: str | None = "calentamiento", hora: int = 10, minuto: int = 0):
    return Actividad("juego", en(dia, hora, minuto), juego=nombre, momento=momento)


def pregunta(dia: date, acierto: bool = True, hora: int = 10, minuto: int = 0, repaso: int | None = None):
    return Actividad("pregunta", en(dia, hora, minuto), acierto=acierto, habilidades=("empatia",), repaso_dias=repaso)


def xp_de(*actividades: Actividad) -> list[int]:
    return [xp for _, xp, _ in xp_por_actividad(actividades)]


# XP ---------------------------------------------------------------------------------------------------


def test_xp_base_de_cada_cosa():
    assert xp_de(juego(HOY)) == [10]
    assert xp_de(juego(HOY, momento="bonus")) == [20]  # el bonus da el doble
    assert xp_de(pregunta(HOY, True)) == [5]
    assert xp_de(pregunta(HOY, False)) == [0]
    assert xp_de(Actividad("caso", en(HOY))) == [10]


def test_la_pausa_suma_una_vez_al_dia_y_los_juegos_de_medicion_no_suman():
    pausas = [juego(HOY, "pausa_activa", None, minuto=m) for m in (0, 5)]
    assert xp_de(*pausas) == [5, 0]
    assert xp_de(juego(HOY, "dictador", None)) == [0]


def test_las_fichas_solo_cuentan_en_el_total_nunca_en_la_liga():
    fichas = Actividad("fichas", en(HOY), fichas=8)
    r = resumen_xp([fichas, juego(HOY)], HOY)
    assert (r.total, r.semana, r.hoy) == (18, 10, 10)
    assert [en_liga for _, _, en_liga in xp_por_actividad([fichas])] == [False]


@pytest.mark.parametrize(("dias", "bonus"), [(1, 0), (2, 5), (3, 10), (5, 20), (30, 20)])
def test_bonus_de_racha(dias, bonus):
    assert bonus_racha(dias) == bonus


def test_el_bonus_de_racha_va_en_la_primera_practica_del_dia():
    ayer, hoy = HOY - timedelta(days=1), HOY
    actividades = [juego(ayer), juego(hoy, minuto=0), juego(hoy, "termometro", "reto", minuto=5)]
    assert xp_de(*actividades) == [10, 15, 10]  # segundo día seguido: +5 solo en la primera de hoy


def test_la_xp_de_la_semana_empieza_el_lunes_en_hora_de_bogota():
    lunes = semana_de(HOY)
    assert lunes == date(2026, 12, 7) and lunes.weekday() == 0
    domingo_noche = datetime(2026, 12, 7, 4, 30, tzinfo=UTC)  # domingo 6 a las 11:30 p. m. en Bogotá
    actividades = [Actividad("juego", domingo_noche, juego="la_fila", momento="reto"), juego(lunes)]
    r = resumen_xp(actividades, HOY)
    assert r.semana == 15  # solo el del lunes (con el bonus de 2 días seguidos)
    assert r.total == 25 and r.hoy == 0
    assert xp_semana_de(actividades, lunes) == 15


# Racha ------------------------------------------------------------------------------------------------


def test_racha_sube_con_dias_seguidos_y_no_duplica_el_mismo_dia():
    dias = [HOY - timedelta(days=i) for i in (3, 2, 1, 0)]
    r = racha([juego(d) for d in dias] + [juego(HOY, minuto=30)], HOY)
    assert (r.dias, r.practico_hoy, r.record, r.guardada, r.ultima_practica) == (4, True, 4, 4, HOY)


def test_racha_de_ayer_se_ve_y_la_de_anteayer_se_ve_en_cero():
    ayer = racha([juego(HOY - timedelta(days=1))], HOY)
    assert (ayer.dias, ayer.practico_hoy) == (1, False)
    anteayer = racha([juego(HOY - timedelta(days=2)), juego(HOY - timedelta(days=3))], HOY)
    assert (anteayer.dias, anteayer.guardada, anteayer.record) == (0, 2, 2)


def test_racha_se_reinicia_tras_un_hueco():
    dias = [HOY - timedelta(days=i) for i in (5, 4, 3, 1, 0)]
    r = racha([pregunta(d) for d in dias], HOY)
    assert (r.dias, r.record) == (2, 3)


def test_la_pausa_y_la_medicion_no_cuentan_para_la_racha():
    r = racha([juego(HOY, "pausa_activa", None), juego(HOY, "confianza", None)], HOY)
    assert (r.dias, r.ultima_practica) == (0, None)


def test_un_caso_y_una_pregunta_fallada_cuentan_como_practica():
    assert racha([Actividad("caso", en(HOY))], HOY).dias == 1
    assert racha([pregunta(HOY, acierto=False)], HOY).dias == 1


# Meta diaria y nivel ----------------------------------------------------------------------------------------


def test_meta_diaria_son_los_tres_momentos_de_hoy():
    ayer = HOY - timedelta(days=1)
    meta = meta_diaria([juego(HOY, momento="calentamiento"), juego(HOY, "termometro", "reto"), juego(ayer, momento="bonus")], HOY)
    assert meta.hechos == ("calentamiento", "reto") and not meta.cumplida
    meta = meta_diaria([juego(HOY, momento=m) for m in ("bonus", "reto", "calentamiento")], HOY)
    assert meta.hechos == ("calentamiento", "reto", "bonus") and meta.cumplida


def test_la_medicion_no_cuenta_para_la_meta():
    assert meta_diaria([juego(HOY, "dictador", "reto")], HOY).hechos == ()


@pytest.mark.parametrize(("xp", "numero", "desde", "hasta"), [(0, 1, 0, 50), (49, 1, 0, 50), (50, 2, 50, 150),
                                                             (150, 3, 150, 300), (1000, 6, 750, 1050)])
def test_nivel(xp, numero, desde, hasta):
    n = nivel(xp)
    assert (n.numero, n.xp_desde, n.xp_hasta) == (numero, desde, hasta)


def test_una_sesion_completa_sube_de_nivel():
    sesion = [juego(HOY, momento="calentamiento"), juego(HOY, "termometro", "reto", minuto=3),
              juego(HOY, "la_fila", "bonus", minuto=6), pregunta(HOY, minuto=1), pregunta(HOY, minuto=2)]
    e = estado_habito(sesion, HOY)
    assert e.xp.total == 10 + 10 + 20 + 5 + 5
    assert e.nivel.numero == 2 and e.meta.cumplida and e.racha.dias == 1


# Lectura de eventos -------------------------------------------------------------------------------------------


def test_lee_juego_completado_como_lo_escriben_los_juegos():
    a = actividad_de_evento(
        "juego_completado",
        {"juego": "que_le_falto", "momento": "reto", "aciertos": 3, "total": 4, "habilidades": ["empatia", 7]},
        en(HOY),
    )
    assert a == Actividad("juego", en(HOY), juego="que_le_falto", momento="reto", habilidades=("empatia",))


def test_lee_respuesta_pregunta_con_repaso():
    datos = {"pregunta_id": "p1", "habilidad_id": "empatia", "correcta": True, "repaso_dias": 90}
    a = actividad_de_evento("respuesta_pregunta", datos, en(HOY))
    assert a.acierto is True and a.repaso_dias == 90 and a.habilidades == ("empatia",)


@pytest.mark.parametrize(
    ("tipo", "datos"),
    [
        ("juego_completado", {}),
        ("juego_completado", {"juego": ""}),
        ("juego_completado", "no es un objeto"),
        ("fichas_confianza", {"fichas": -3}),
        ("fichas_confianza", {"fichas": True}),
        ("ingreso", {"juego": "que_le_falto"}),
    ],
)
def test_un_evento_raro_no_cuenta(tipo, datos):
    assert actividad_de_evento(tipo, datos, en(HOY)) is None


def test_un_momento_desconocido_queda_sin_momento():
    a = actividad_de_evento("juego_completado", {"juego": "la_fila", "momento": "otro", "habilidades": "x"}, en(HOY))
    assert a.momento is None and a.habilidades == ()

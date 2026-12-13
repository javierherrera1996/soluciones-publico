"""Selector de la siguiente pregunta (SPEC §8.3): zona de desafío, nada repetido en 7 días, una habilidad nueva por
día y repasos a 1, 3, 7 y 90 días de dominar. Funciones puras: el reloj y el estado entran como datos."""

from datetime import UTC, datetime, timedelta

import pytest

from app.motor.elo import p_acierto
from app.motor.selector import (
    Candidata,
    EstadoHabilidad,
    FilaHistorial,
    Historial,
    elegir,
    repaso_pendiente,
)

AHORA = datetime(2026, 12, 12, 15, 0, tzinfo=UTC)  # 10:00 a. m. en Bogotá
DIA = timedelta(days=1)
B_07 = -0.8473  # con theta = 0, p_acierto ≈ 0,70


def historial(*respuestas: tuple[str, str | None, datetime]) -> Historial:
    """(pregunta, habilidad, cuándo) → Historial, como lo arma el repositorio (primera y última por pregunta)."""
    filas: dict[str, FilaHistorial] = {}
    for pid, h, t in respuestas:
        f = filas.get(pid)
        filas[pid] = FilaHistorial(pid, h, min(t, f.primera) if f else t, max(t, f.ultima) if f else t)
    return Historial.desde(filas.values())


def practicada(p: float, theta: float = 0.0, intentos: int = 3, dominada_en: datetime | None = None):
    return EstadoHabilidad(p_dominio=p, theta=theta, intentos=intentos, dominada_en=dominada_en)


# Básico ---------------------------------------------------------------------------------------


def test_sin_candidatas_none():
    assert elegir([], {}, Historial(), AHORA) is None


def test_primera_vez_elige_la_mas_cercana_a_07_en_la_zona():
    candidatas = [
        Candidata("dificil", "empatia", 2.0),
        Candidata("justa", "empatia", B_07),
        Candidata("facil", "empatia", -3.0),
    ]
    e = elegir(candidatas, {}, Historial(), AHORA)
    assert (e.pregunta_id, e.habilidad_id, e.motivo, e.repaso_dias) == ("justa", "empatia", "desafio", None)
    assert e.p_acierto == pytest.approx(0.70, abs=1e-3) and e.en_zona


def test_usa_el_theta_de_la_persona_en_esa_habilidad():
    candidatas = [Candidata("b0", "empatia", 0.0), Candidata("b1", "empatia", 1.0), Candidata("b2", "empatia", 2.0)]
    estados = {"empatia": practicada(0.5, theta=1.85)}
    e = elegir(candidatas, estados, Historial(), AHORA)
    assert e.pregunta_id == "b1" and e.p_acierto == pytest.approx(p_acierto(1.85, 1.0))
    assert 0.6 <= e.p_acierto <= 0.8


def test_si_ninguna_cae_en_la_zona_elige_la_mas_cercana():
    candidatas = [Candidata("muy-dificil", "empatia", 3.0), Candidata("dificil", "empatia", 1.0)]
    e = elegir(candidatas, {}, Historial(), AHORA)
    assert e.pregunta_id == "dificil" and not e.en_zona


def test_empate_se_rompe_por_id():
    candidatas = [Candidata("p-b", "empatia"), Candidata("p-a", "empatia"), Candidata("p-c", "empatia")]
    assert elegir(candidatas, {}, Historial(), AHORA).pregunta_id == "p-a"
    assert elegir(list(reversed(candidatas)), {}, Historial(), AHORA).pregunta_id == "p-a"


def test_habilidad_con_menor_p_dominio():
    candidatas = [Candidata("e1", "empatia", B_07), Candidata("l1", "lenguaje_claro", 3.0)]
    estados = {"empatia": practicada(0.80), "lenguaje_claro": practicada(0.40)}
    e = elegir(candidatas, estados, Historial(), AHORA)
    assert e.habilidad_id == "lenguaje_claro"  # manda la habilidad, aunque su pregunta no esté en la zona


# Nada repetido en 7 días ------------------------------------------------------------------------


def test_no_repite_una_pregunta_en_7_dias():
    candidatas = [Candidata("p1", "empatia", B_07), Candidata("p2", "empatia", 3.0)]
    estados = {"empatia": practicada(0.5)}
    casi_7 = historial(("p1", "empatia", AHORA - 7 * DIA + timedelta(minutes=1)))
    assert elegir(candidatas, estados, casi_7, AHORA).pregunta_id == "p2"
    justo_7 = historial(("p1", "empatia", AHORA - 7 * DIA))
    assert elegir(candidatas, estados, justo_7, AHORA).pregunta_id == "p1"


def test_cuenta_la_ultima_vez_que_la_respondio():
    candidatas = [Candidata("p1", "empatia")]
    h = historial(("p1", "empatia", AHORA - 30 * DIA), ("p1", "empatia", AHORA - DIA))
    assert elegir(candidatas, {"empatia": practicada(0.5)}, h, AHORA) is None


def test_todas_respondidas_esta_semana_none():
    candidatas = [Candidata("p1", "empatia"), Candidata("p2", None)]
    h = historial(("p1", "empatia", AHORA - DIA), ("p2", None, AHORA - DIA))
    assert elegir(candidatas, {"empatia": practicada(0.5)}, h, AHORA) is None


# Una habilidad nueva por día ----------------------------------------------------------------------


def test_maximo_una_habilidad_nueva_por_dia():
    candidatas = [Candidata("e1", "empatia"), Candidata("e2", "empatia"), Candidata("l1", "lenguaje_claro")]
    # Hoy empezó empatía y le fue bien (0,71); lenguaje claro sigue nueva (0,30) pero hoy ya no entra.
    hoy = historial(("e1", "empatia", AHORA - timedelta(hours=1)))
    estados = {"empatia": practicada(0.71, intentos=1)}
    assert elegir(candidatas, estados, hoy, AHORA).pregunta_id == "e2"
    # Si empatía la empezó ayer (hora de Bogotá), mañana ya puede empezar otra: la de menor P(L).
    ayer = historial(("e1", "empatia", AHORA - DIA))
    assert elegir(candidatas, estados, ayer, AHORA).pregunta_id == "l1"


def test_tope_de_habilidades_nuevas_configurable_o_sin_tope():
    candidatas = [Candidata("e2", "empatia"), Candidata("l1", "lenguaje_claro"), Candidata("m1", "manejo_conflicto")]
    estados = {"empatia": practicada(0.71, intentos=1)}
    hoy = historial(("e1", "empatia", AHORA - timedelta(hours=1)))
    assert elegir(candidatas, estados, hoy, AHORA, nuevas_por_dia=1).pregunta_id == "e2"
    assert elegir(candidatas, estados, hoy, AHORA, nuevas_por_dia=2).pregunta_id == "l1"
    dos_hoy = historial(
        ("e1", "empatia", AHORA - timedelta(hours=2)), ("l0", "lenguaje_claro", AHORA - timedelta(hours=1))
    )
    estados["lenguaje_claro"] = practicada(0.71, intentos=1)
    assert elegir(candidatas, estados, dos_hoy, AHORA, nuevas_por_dia=2).pregunta_id == "e2"  # ya empezó 2
    assert elegir(candidatas, estados, dos_hoy, AHORA, nuevas_por_dia=None).pregunta_id == "m1"  # sin tope


def test_repetir_si_no_hay_elige_la_respondida_hace_mas_tiempo():
    candidatas = [Candidata("p1", "empatia"), Candidata("p2", None), Candidata("p3", "empatia")]
    estados = {"empatia": practicada(0.5, theta=0.4)}
    h = historial(("p1", "empatia", AHORA - 2 * DIA), ("p2", None, AHORA - 3 * DIA), ("p3", "empatia", AHORA - DIA))
    assert elegir(candidatas, estados, h, AHORA) is None
    e = elegir(candidatas, estados, h, AHORA, repetir_si_no_hay=True)
    assert (e.pregunta_id, e.habilidad_id, e.motivo, e.p_acierto) == ("p2", None, "repetida", 0.5)
    h = historial(("p1", "empatia", AHORA - 2 * DIA), ("p2", None, AHORA - DIA), ("p3", "empatia", AHORA - DIA))
    e = elegir(candidatas, estados, h, AHORA, repetir_si_no_hay=True)
    assert (e.pregunta_id, e.p_acierto) == ("p1", pytest.approx(p_acierto(0.4, 0.0)))


def test_repetir_solo_cuando_no_queda_nada_y_sin_saltarse_el_tope():
    candidatas = [Candidata("p1", "empatia"), Candidata("l1", "lenguaje_claro")]
    h = historial(("p1", "empatia", AHORA - timedelta(hours=1)))
    estados = {"empatia": practicada(0.71, intentos=1)}
    # Hay una nueva (l1) pero hoy ya empezó una habilidad: repite p1 en vez de abrir otra.
    e = elegir(candidatas, estados, h, AHORA, repetir_si_no_hay=True)
    assert (e.pregunta_id, e.motivo) == ("p1", "repetida")
    # Sin tope, la nueva va antes que repetir.
    assert elegir(candidatas, estados, h, AHORA, nuevas_por_dia=None, repetir_si_no_hay=True).pregunta_id == "l1"
    assert elegir([Candidata("l1", "lenguaje_claro")], estados, h, AHORA, repetir_si_no_hay=True) is None


def test_el_dia_es_el_de_bogota():
    candidatas = [Candidata("e2", "empatia"), Candidata("l1", "lenguaje_claro")]
    estados = {"empatia": practicada(0.71, intentos=1)}
    # 03:00 UTC del 12 de diciembre son las 10:00 p. m. del 11 en Bogotá: fue ayer.
    anoche = historial(("e1", "empatia", datetime(2026, 12, 12, 3, 0, tzinfo=UTC)))
    assert elegir(candidatas, estados, anoche, AHORA).pregunta_id == "l1"
    # 05:30 UTC del 12 ya es el 12 en Bogotá: fue hoy.
    madrugada = historial(("e1", "empatia", datetime(2026, 12, 12, 5, 30, tzinfo=UTC)))
    assert elegir(candidatas, estados, madrugada, AHORA).pregunta_id == "e2"


def test_una_habilidad_practicada_en_la_practica_no_es_nueva():
    """Con intentos en `dominio` (p. ej. por la autoevaluación de un caso) no cuenta como habilidad nueva."""
    candidatas = [Candidata("l1", "lenguaje_claro"), Candidata("m1", "manejo_conflicto")]
    hoy = historial(("e1", "empatia", AHORA - timedelta(hours=1)))
    estados = {"empatia": practicada(0.71, intentos=1), "lenguaje_claro": practicada(0.45, intentos=4)}
    assert elegir(candidatas, estados, hoy, AHORA).pregunta_id == "l1"


def test_si_solo_quedan_habilidades_nuevas_y_ya_empezo_una_va_a_las_sin_habilidad():
    candidatas = [Candidata("l1", "lenguaje_claro"), Candidata("s1", None, 2.0), Candidata("s2", None, B_07)]
    hoy = historial(("e1", "empatia", AHORA - timedelta(hours=1)))
    e = elegir(candidatas, {"empatia": practicada(0.71, intentos=1)}, hoy, AHORA)
    assert (e.pregunta_id, e.habilidad_id, e.motivo) == ("s2", None, "sin_habilidad")
    assert e.en_zona  # con theta = 0
    assert elegir(candidatas[:1], {"empatia": practicada(0.71, intentos=1)}, hoy, AHORA) is None


def test_las_preguntas_sin_habilidad_van_despues_de_las_de_habilidad():
    candidatas = [Candidata("s1", None, B_07), Candidata("e1", "empatia", 3.0)]
    assert elegir(candidatas, {}, Historial(), AHORA).pregunta_id == "e1"
    assert elegir([Candidata("s1", None, B_07)], {}, Historial(), AHORA).motivo == "sin_habilidad"


# Repasos a 1, 3, 7 y 90 días ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("desde_dominio", "ultima", "esperado"),
    [
        (timedelta(hours=23), None, None),  # todavía no toca
        (DIA, None, 1),
        (2 * DIA, None, 1),
        (3 * DIA, None, 3),
        (10 * DIA, None, 7),  # se saltó el de 1, 3 y 7: un repaso los cubre
        (90 * DIA, None, 90),
        (91 * DIA, 8 * DIA, 90),  # hizo el de 7 (en el día 8) pero no el de 90
        (91 * DIA, 90 * DIA + timedelta(hours=1), None),  # ya hizo el de 90
        (5 * DIA, 3 * DIA, None),  # hizo el de 3 y el de 7 no ha vencido
        (5 * DIA, 2 * DIA, 3),  # respondió el día 2: no cuenta para el de 3
    ],
)
def test_repaso_pendiente(desde_dominio, ultima, esperado):
    dominada_en = AHORA - desde_dominio
    ultima_en_habilidad = dominada_en + ultima if ultima is not None else None
    assert repaso_pendiente(dominada_en, ultima_en_habilidad, AHORA) == esperado


def test_repaso_pendiente_sin_dominar_y_con_dias_propios():
    assert repaso_pendiente(None, None, AHORA) is None
    assert repaso_pendiente(AHORA - DIA, None, AHORA, dias=(2, 5)) is None
    assert repaso_pendiente(AHORA - 2 * DIA, None, AHORA, dias=(5, 2)) == 2


def test_el_repaso_va_antes_que_el_desafio_y_prefiere_preguntas_ya_respondidas():
    dominada_en = AHORA - 91 * DIA
    candidatas = [
        Candidata("e-nueva", "empatia", B_07),  # la más cercana a 0,7, pero nunca la respondió
        Candidata("e-vista", "empatia", 3.0),
        Candidata("l1", "lenguaje_claro", B_07),
    ]
    estados = {"empatia": practicada(0.97, dominada_en=dominada_en), "lenguaje_claro": practicada(0.40)}
    h = historial(("e-vista", "empatia", dominada_en - DIA), ("e2", "empatia", dominada_en + 8 * DIA))
    e = elegir(candidatas, estados, h, AHORA)
    assert (e.pregunta_id, e.habilidad_id, e.motivo, e.repaso_dias) == ("e-vista", "empatia", "repaso", 90)
    # Hecho el repaso, vuelve al desafío: la habilidad con menor P(L).
    h = historial(("e-vista", "empatia", AHORA - timedelta(hours=1)))
    assert elegir(candidatas, estados, h, AHORA).habilidad_id == "lenguaje_claro"


def test_repaso_sin_preguntas_ya_vistas_usa_la_mas_cercana_a_07():
    estados = {"empatia": practicada(0.96, dominada_en=AHORA - DIA)}
    candidatas = [Candidata("e1", "empatia", 2.0), Candidata("e2", "empatia", B_07)]
    e = elegir(candidatas, estados, Historial(), AHORA)
    assert (e.pregunta_id, e.motivo, e.repaso_dias) == ("e2", "repaso", 1)


def test_repaso_sin_preguntas_disponibles_no_bloquea():
    """Si todo lo de la habilidad se respondió esta semana, el repaso espera y sigue el desafío."""
    estados = {"empatia": practicada(0.96, dominada_en=AHORA - 3 * DIA), "lenguaje_claro": practicada(0.5)}
    candidatas = [Candidata("e1", "empatia"), Candidata("l1", "lenguaje_claro")]
    h = historial(("e1", "empatia", AHORA - 4 * DIA))
    e = elegir(candidatas, estados, h, AHORA)
    assert (e.pregunta_id, e.motivo) == ("l1", "desafio")


def test_varios_repasos_va_el_mas_atrasado():
    estados = {
        "empatia": practicada(0.96, dominada_en=AHORA - 2 * DIA),  # repaso de 1 día, vencido hace 1 día
        "lenguaje_claro": practicada(0.97, dominada_en=AHORA - 8 * DIA),  # repaso de 7 días, vencido hace 1 día
        "manejo_conflicto": practicada(0.98, dominada_en=AHORA - 4 * DIA),  # repaso de 3 días, vencido hace 1 día
    }
    candidatas = [Candidata("e1", "empatia"), Candidata("l1", "lenguaje_claro"), Candidata("m1", "manejo_conflicto")]
    e = elegir(candidatas, estados, Historial(), AHORA)
    assert e.motivo == "repaso"
    # Los tres vencieron hace un día exacto: desempata la menor P(L).
    assert (e.habilidad_id, e.repaso_dias) == ("empatia", 1)
    estados["lenguaje_claro"] = practicada(0.97, dominada_en=AHORA - 9 * DIA)  # ahora este es el más atrasado
    assert (elegir(candidatas, estados, Historial(), AHORA).habilidad_id) == "lenguaje_claro"


def test_dias_de_repaso_configurables():
    estados = {"empatia": practicada(0.96, dominada_en=AHORA - DIA), "lenguaje_claro": practicada(0.5)}
    candidatas = [Candidata("e1", "empatia"), Candidata("l1", "lenguaje_claro")]
    assert elegir(candidatas, estados, Historial(), AHORA).motivo == "repaso"
    e = elegir(candidatas, estados, Historial(), AHORA, dias_repaso=(3, 90))
    assert (e.habilidad_id, e.motivo) == ("lenguaje_claro", "desafio")


def test_historial_desde_filas():
    t = AHORA - 10 * DIA
    h = Historial.desde([
        FilaHistorial("p1", "empatia", t, t + DIA),
        FilaHistorial("p2", "empatia", t - DIA, t + 2 * DIA),
        FilaHistorial("p3", None, t, t + 4 * DIA),  # hace 6 días
    ])
    assert h.ultima_por_pregunta == {"p1": t + DIA, "p2": t + 2 * DIA, "p3": t + 4 * DIA}
    assert h.ultima_por_habilidad == {"empatia": t + 2 * DIA}
    assert h.primera_por_habilidad == {"empatia": t - DIA}
    assert h.vista_hace_poco("p3", AHORA)
    assert not h.vista_hace_poco("p2", AHORA) and not h.vista_hace_poco("x", AHORA)  # p2: hace 8 días

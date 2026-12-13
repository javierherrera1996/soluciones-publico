"""La sesión diaria sin base (SPEC §8.6): LinUCB en Python puro, el plan de los tres momentos y qué momentos
quedan hechos con los eventos del día."""

import math
import random
from datetime import UTC, date, datetime, timedelta

import pytest

from app.db.modelos import DIMENSION_DE_HABILIDAD
from app.sesion import linucb
from app.sesion.hechos import EventoDia, momentos_hechos
from app.sesion.juegos import BRAZOS, JUEGOS, ruta
from app.sesion.plan import DIMENSION_CONTEXTO, Persona, contexto, planear, retos_permitidos
from app.sesion.servicio import dia_en_utc, racha

AHORA = datetime(2026, 12, 12, 15, 0, tzinfo=UTC)  # 10:00 a. m. en Bogotá
DIA = timedelta(days=1)
DIMS = dict(DIMENSION_DE_HABILIDAD)


# LinUCB ------------------------------------------------------------------------------------------------------------


def _inversa(m: list[list[float]]) -> list[list[float]]:
    """Gauss-Jordan, solo para comprobar Sherman–Morrison."""
    n = len(m)
    a = [fila[:] + [1.0 if i == j else 0.0 for j in range(n)] for i, fila in enumerate(m)]
    for c in range(n):
        p = max(range(c, n), key=lambda f: abs(a[f][c]))
        a[c], a[p] = a[p], a[c]
        pivote = a[c][c]
        a[c] = [x / pivote for x in a[c]]
        for f in range(n):
            if f != c:
                factor = a[f][c]
                a[f] = [x - factor * y for x, y in zip(a[f], a[c], strict=True)]
    return [fila[n:] for fila in a]


def test_un_brazo_nuevo_solo_tiene_incertidumbre():
    brazo = linucb.Brazo.nuevo(3)
    x = [1.0, 0.3, 1.0]
    assert brazo.theta() == [0.0, 0.0, 0.0]
    assert brazo.puntaje(x) == pytest.approx(0.5 * math.sqrt(sum(v * v for v in x)))


def test_sherman_morrison_da_la_inversa_de_a():
    rng = random.Random(7)
    brazo = linucb.Brazo.nuevo(4)
    a = [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]
    for _ in range(25):
        x = [1.0] + [rng.random() for _ in range(3)]
        brazo.actualizar(x, rng.uniform(-0.1, 0.3))
        a = [[a[i][j] + x[i] * x[j] for j in range(4)] for i in range(4)]
    esperada = _inversa(a)
    for i in range(4):
        for j in range(4):
            assert brazo.a_inv[i][j] == pytest.approx(esperada[i][j], abs=1e-4)
    assert brazo.n == 25


def test_aprende_cual_brazo_sube_mas_el_dominio():
    """Con recompensas que dependen del contexto, cada brazo gana donde de verdad sube más P(L)."""
    brazos = {"a": linucb.Brazo.nuevo(2), "b": linucb.Brazo.nuevo(2)}
    rng = random.Random(1)
    for _ in range(300):
        p = rng.random()
        x = [1.0, p]
        elegido = linucb.elegir({"a": x, "b": x}, brazos).brazo
        recompensa = 0.2 * p if elegido == "a" else 0.2 * (1 - p)  # «a» sirve a quien va bien; «b», a quien empieza
        brazos[elegido].actualizar(x, recompensa)
    assert linucb.elegir({"a": [1.0, 0.95], "b": [1.0, 0.95]}, brazos).brazo == "a"
    assert linucb.elegir({"a": [1.0, 0.05], "b": [1.0, 0.05]}, brazos).brazo == "b"


def test_elegir_con_ventaja_y_empates():
    x = [1.0, 0.3]
    assert linucb.elegir({"a": x, "b": x}, {}).brazo == "a"  # empate: el primero
    assert linucb.elegir({"a": x, "b": x}, {}, ventaja={"b": 0.1}).brazo == "b"


# Catálogo ----------------------------------------------------------------------------------------------------------


def test_los_brazos_respetan_los_tipos_de_juego():
    assert {JUEGOS[j].tipo for j in BRAZOS["calentamiento"]} == {"rapido"}
    assert {JUEGOS[j].tipo for j in BRAZOS["bonus"]} == {"rapido"}
    assert {JUEGOS[j].tipo for j in BRAZOS["reto"]} == {"decidir", "producir"}
    assert JUEGOS["pregunta_manual"].habilidades == set(DIMS)  # el banco tiene preguntas de las diez
    assert all(JUEGOS[j].habilidades <= set(DIMS) for j in JUEGOS)
    assert ruta("la_fila", "atencion_diferencial", "bonus") == "/jugar/la-fila?habilidad=atencion_diferencial&momento=bonus"


@pytest.mark.parametrize(
    ("anterior", "permitidos"),
    [
        (None, ["termometro", "conversacion", "traducelo_claro"]),
        ("termometro", ["conversacion", "traducelo_claro"]),  # decidir → producir
        ("conversacion", ["termometro"]),  # producir → decidir
        ("traducelo_claro", ["termometro"]),
    ],
)
def test_el_reto_alterna_decidir_y_producir_y_no_repite_juego(anterior, permitidos):
    assert retos_permitidos(anterior) == permitidos
    assert anterior not in permitidos


# Plan --------------------------------------------------------------------------------------------------------------


def _por_momento(plan):
    return {m.momento: m for m in plan}


def test_persona_nueva_cubre_las_tres_dimensiones():
    plan = _por_momento(planear(Persona(), DIMS, {}, AHORA))
    assert list(plan) == ["calentamiento", "reto", "bonus"]
    assert {DIMS[m.habilidad_id] for m in plan.values()} == {"tecnica", "socioemocional", "estrategica"}
    assert JUEGOS[plan["reto"].juego].tipo in {"decidir", "producir"}
    assert JUEGOS[plan["calentamiento"].juego].tipo == JUEGOS[plan["bonus"].juego].tipo == "rapido"
    assert all(m.motivo == "mas_debil" and m.p_antes == 0.3 for m in plan.values())
    for m in plan.values():
        assert m.habilidad_id in JUEGOS[m.juego].habilidades
        assert len(m.contexto) == DIMENSION_CONTEXTO


def test_el_reto_va_a_la_dimension_mas_debil_que_puede_entrenar():
    # Estratégicas es la más débil, pero termómetro no la entrena: el reto toma la siguiente (socioemocionales).
    p = {h: 0.8 for h in DIMS} | {"orientacion_ciudadania": 0.3, "trabajo_equipo": 0.3, "adaptacion_aprendizaje": 0.3}
    p |= {"manejo_conflicto": 0.4, "empatia": 0.5, "autocuidado": 0.6}
    plan = _por_momento(planear(Persona(p_de=p, reto_anterior="conversacion"), DIMS, {}, AHORA))
    assert (plan["reto"].juego, plan["reto"].habilidad_id) == ("termometro", "manejo_conflicto")
    # El calentamiento (pregunta del Manual) toma estratégicas, la más débil que quedó, en su habilidad más débil.
    assert (plan["calentamiento"].juego, DIMS[plan["calentamiento"].habilidad_id]) == ("pregunta_manual", "estrategica")
    assert plan["calentamiento"].habilidad_id == "orientacion_ciudadania"  # empate en 0,3: la primera del orden
    # El bonus, técnicas, con otro juego si alguno la entrena.
    assert DIMS[plan["bonus"].habilidad_id] == "tecnica" and plan["bonus"].juego != "pregunta_manual"


def test_con_producir_toca_la_dimension_mas_debil():
    p = {h: 0.8 for h in DIMS} | {"orientacion_ciudadania": 0.2}
    plan = _por_momento(planear(Persona(p_de=p, reto_anterior="termometro"), DIMS, {}, AHORA))
    # Solo conversación entrena una estratégica (orientación a la ciudadanía).
    assert (plan["reto"].juego, plan["reto"].habilidad_id) == ("conversacion", "orientacion_ciudadania")


def test_un_repaso_vencido_va_primero_en_el_calentamiento():
    p = {h: 0.3 for h in DIMS} | {"empatia": 0.97, "lenguaje_claro": 0.96}
    repasos = {"lenguaje_claro": AHORA - 2 * DIA, "empatia": AHORA - 5 * DIA}  # el más atrasado primero
    plan = _por_momento(planear(Persona(p_de=p, repasos=repasos), DIMS, {}, AHORA))
    assert (plan["calentamiento"].juego, plan["calentamiento"].habilidad_id, plan["calentamiento"].motivo) == (
        "pregunta_manual", "empatia", "repaso",
    )


def test_linucb_elige_el_formato_del_calentamiento():
    """La pregunta del Manual es lo usual, pero si LinUCB ve que otro rápido sube mucho más P(L), lo elige."""
    # Socioemocionales (la más débil) va al reto con termómetro; el calentamiento toca técnicas.
    p = {h: 0.6 for h in DIMS} | {"empatia": 0.2, "manejo_conflicto": 0.2, "autocuidado": 0.2}
    p |= {"atencion_diferencial": 0.3, "protocolos_atencion": 0.5, "gestion_peticiones": 0.5, "lenguaje_claro": 0.5}
    persona = Persona(p_de=p, reto_anterior="conversacion")
    sin_datos = _por_momento(planear(persona, DIMS, {}, AHORA))
    assert sin_datos["reto"].juego == "termometro"
    assert (sin_datos["calentamiento"].juego, sin_datos["calentamiento"].habilidad_id) == ("pregunta_manual", "atencion_diferencial")
    # Sin datos, un brazo nuevo tiene mucha incertidumbre: LinUCB lo prueba. Con datos, gana el que más sube P(L).
    brazos = {}
    for juego, recompensa in (("pregunta_manual", 0.0), ("que_le_falto", 0.0), ("la_fila", 0.6)):
        brazo = linucb.Brazo.nuevo(DIMENSION_CONTEXTO)
        for _ in range(40):
            brazo.actualizar(contexto(persona, "atencion_diferencial", AHORA), recompensa)
        brazos[("calentamiento", juego)] = brazo
    plan = _por_momento(planear(persona, DIMS, brazos, AHORA))
    assert (plan["calentamiento"].juego, plan["calentamiento"].habilidad_id) == ("la_fila", "atencion_diferencial")
    # El brazo es del calentamiento: en el bonus, la fila no tiene esa ventaja.
    assert plan["bonus"].juego != "la_fila"


def test_el_contexto():
    persona = Persona(
        p_de={"empatia": 0.71234}, ultima_de={"empatia": AHORA - 3 * DIA}, racha=45, canal="telefono"
    )
    assert contexto(persona, "empatia", AHORA) == [1.0, 0.7123, 0.1, 1.0, 0.0, 1.0, 0.0]
    assert contexto(Persona(), "empatia", AHORA) == [1.0, 0.3, 1.0, 0.0, 0.0, 0.0, 0.0]


def test_sin_habilidades_no_hay_plan():
    with pytest.raises(ValueError):
        planear(Persona(), {}, {}, AHORA)


# Hechos ------------------------------------------------------------------------------------------------------------

PLAN = {"calentamiento": "pregunta_manual", "reto": "termometro", "bonus": "la_fila"}


def _e(minuto: int, tipo: str = "respuesta_pregunta", **datos) -> EventoDia:
    return EventoDia(tipo, AHORA + timedelta(minutes=minuto), datos)


def test_sin_eventos_nada_esta_hecho():
    assert momentos_hechos(PLAN, []) == {}


def test_tres_respuestas_hacen_el_calentamiento():
    assert momentos_hechos(PLAN, [_e(1), _e(2)]) == {}
    assert momentos_hechos(PLAN, [_e(1), _e(2), _e(3)]) == {"calentamiento": AHORA + timedelta(minutes=3)}


def test_juego_completado_con_momento_y_sin_el():
    eventos = [
        _e(5, "juego_completado", juego="termometro", momento="reto", aciertos=3, total=4),
        _e(9, "juego_completado", juego="la_fila"),  # sin momento: el primer pendiente con ese juego
        _e(10, "juego_completado", juego="conversacion"),  # no está en el plan
    ]
    assert momentos_hechos(PLAN, eventos) == {"reto": AHORA + timedelta(minutes=5), "bonus": AHORA + timedelta(minutes=9)}


def test_las_respuestas_de_un_juego_completado_no_cuentan_dos_veces():
    plan = {"calentamiento": "pregunta_manual", "reto": "conversacion", "bonus": "pregunta_manual"}
    eventos = [_e(1), _e(2), _e(3), _e(4, "juego_completado", juego="pregunta_manual", momento="calentamiento", total=3)]
    assert set(momentos_hechos(plan, eventos)) == {"calentamiento"}
    assert set(momentos_hechos(plan, [*eventos, _e(5), _e(6), _e(7)])) == {"calentamiento", "bonus"}


# Racha y día -------------------------------------------------------------------------------------------------------


def test_racha():
    hoy = date(2026, 12, 12)
    assert racha([], hoy) == 0
    assert racha([hoy, hoy - DIA, hoy - 2 * DIA, hoy - 4 * DIA], hoy) == 3
    assert racha([hoy - DIA, hoy - 2 * DIA], hoy) == 2  # hoy todavía no practicó
    assert racha([hoy - 2 * DIA], hoy) == 0


def test_el_dia_es_de_bogota():
    inicio, fin = dia_en_utc(date(2026, 12, 12))
    assert (inicio, fin) == (datetime(2026, 12, 12, 5, 0, tzinfo=UTC), datetime(2026, 12, 13, 5, 0, tzinfo=UTC))

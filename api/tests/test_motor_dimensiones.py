"""El motor por dimensión (SPEC §8.5): avance de cada dimensión, el desafío va primero a la dimensión más débil, la
habilidad que pide la sesión diaria (`?habilidad=`) y GET /v1/yo/dominio con el repositorio falso del motor."""

from datetime import UTC, datetime, timedelta

import pytest
from test_motor_selector import B_07, historial, practicada
from test_practica import ok
from test_preguntas_usuario import ALTERADO_P1, HORARIOS, Contexto, RepositorioMotorFalso, cliente, ctx, repo  # noqa: F401

from app.db.modelos import DIMENSION_DE_HABILIDAD, DIMENSIONES
from app.motor.dimensiones import NOMBRES, avances, clave_habilidad, de_mas_debil_a_mas_fuerte, promedio
from app.motor.selector import Candidata, EstadoHabilidad, Historial, elegir

AHORA = datetime(2026, 12, 12, 15, 0, tzinfo=UTC)
DIA = timedelta(days=1)
DIMS = dict(DIMENSION_DE_HABILIDAD)


# Funciones puras ---------------------------------------------------------------------------------------------------


def test_nombres_y_orden_de_las_dimensiones():
    assert tuple(NOMBRES) == DIMENSIONES == ("tecnica", "socioemocional", "estrategica")
    assert set(DIMS.values()) == set(DIMENSIONES)


def test_el_avance_es_el_promedio_con_p_l0_para_lo_no_practicado():
    assert promedio([]) == 0.3
    assert avances(DIMS, {}) == {"tecnica": 0.3, "socioemocional": 0.3, "estrategica": 0.3}
    a = avances(DIMS, {"empatia": 0.9, "manejo_conflicto": 0.6})
    assert a["socioemocional"] == pytest.approx((0.9 + 0.6 + 0.3) / 3, abs=1e-4)
    assert a["tecnica"] == a["estrategica"] == 0.3


def test_la_mas_debil_y_los_empates():
    assert de_mas_debil_a_mas_fuerte({"tecnica": 0.3, "socioemocional": 0.3, "estrategica": 0.3}) == list(DIMENSIONES)
    assert de_mas_debil_a_mas_fuerte({"tecnica": 0.5, "socioemocional": 0.4, "estrategica": 0.6})[0] == "socioemocional"


def test_la_clave_pone_primero_la_dimension_mas_debil():
    p = {"empatia": 0.1, "lenguaje_claro": 0.2, "protocolos_atencion": 0.9, "atencion_diferencial": 0.9, "gestion_peticiones": 0.9}
    a = avances(DIMS, p)
    orden = sorted(DIMS, key=lambda h: clave_habilidad(h, DIMS, a, p))
    # Socioemocionales = (0,1 + 0,3 + 0,3) / 3 = 0,2333 va antes que estratégicas (0,30) y que técnicas (0,575).
    assert orden[0] == "empatia"
    assert [DIMS[h] for h in orden[:3]] == ["socioemocional"] * 3
    assert [DIMS[h] for h in orden[3:6]] == ["estrategica"] * 3


# Selector ----------------------------------------------------------------------------------------------------------


def candidatas_de(*habilidades: str) -> list[Candidata]:
    return [Candidata(f"p-{h}", h, B_07) for h in habilidades]


def test_el_desafio_va_a_la_dimension_mas_debil_y_a_su_habilidad_mas_debil():
    # Lenguaje claro es la habilidad más débil, pero técnicas va mejor en promedio que socioemocionales.
    estados = {
        "lenguaje_claro": practicada(0.2), "gestion_peticiones": practicada(0.95), "protocolos_atencion": practicada(0.95),
        "atencion_diferencial": practicada(0.95), "empatia": practicada(0.4), "manejo_conflicto": practicada(0.35),
        "autocuidado": practicada(0.5), "orientacion_ciudadania": practicada(0.9), "trabajo_equipo": practicada(0.9),
        "adaptacion_aprendizaje": practicada(0.9),
    }
    candidatas = candidatas_de(*DIMS)
    sin_dimension = elegir(candidatas, estados, Historial(), AHORA)
    assert sin_dimension.habilidad_id == "lenguaje_claro"  # como en el sprint 3
    con_dimension = elegir(candidatas, estados, Historial(), AHORA, dimension_de=DIMS)
    assert (con_dimension.habilidad_id, con_dimension.motivo) == ("manejo_conflicto", "desafio")


def test_la_preferida_va_primero_pero_no_salta_un_repaso():
    estados = {h: practicada(0.5) for h in DIMS}
    candidatas = candidatas_de(*DIMS)
    e = elegir(candidatas, estados, Historial(), AHORA, dimension_de=DIMS, preferida="trabajo_equipo")
    assert e.habilidad_id == "trabajo_equipo"
    estados["empatia"] = practicada(0.97, dominada_en=AHORA - 2 * DIA)  # repaso del día 1 vencido
    e = elegir(candidatas, estados, Historial(), AHORA, dimension_de=DIMS, preferida="trabajo_equipo")
    assert (e.habilidad_id, e.motivo) == ("empatia", "repaso")


def test_la_preferida_respeta_el_tope_de_habilidades_nuevas_y_los_7_dias():
    estados = {"empatia": practicada(0.5)}
    # Hoy ya empezó una habilidad nueva (lenguaje claro): trabajo en equipo, nueva, tendrá que esperar.
    h = historial(("p-lenguaje_claro", "lenguaje_claro", AHORA - timedelta(hours=1)))
    estados["lenguaje_claro"] = practicada(0.4, intentos=1)
    candidatas = candidatas_de("empatia", "trabajo_equipo") + [Candidata("p-lenguaje_claro-2", "lenguaje_claro", B_07)]
    e = elegir(candidatas, estados, h, AHORA, dimension_de=DIMS, preferida="trabajo_equipo")
    assert e.habilidad_id != "trabajo_equipo"
    # Sin preguntas disponibles de la preferida (todas vistas en la semana), sigue la regla de siempre.
    h = historial(("p-trabajo_equipo", "trabajo_equipo", AHORA - DIA))
    estados = {"empatia": practicada(0.5), "trabajo_equipo": practicada(0.4)}
    e = elegir(candidatas_de("empatia", "trabajo_equipo"), estados, h, AHORA, dimension_de=DIMS, preferida="trabajo_equipo")
    assert e.habilidad_id == "empatia"


def test_una_preferida_que_no_existe_no_cambia_nada():
    estados = {h: practicada(0.5) for h in DIMS}
    candidatas = candidatas_de(*DIMS)
    assert elegir(candidatas, estados, Historial(), AHORA, dimension_de=DIMS, preferida="paciencia") == elegir(
        candidatas, estados, Historial(), AHORA, dimension_de=DIMS
    )


# Rutas -------------------------------------------------------------------------------------------------------------


def test_siguiente_con_habilidad_preferida(cliente, repo: RepositorioMotorFalso, ctx: Contexto):  # noqa: F811
    ctx.perfil = ctx.perfil.model_copy(update={"es_demo": True})  # sin tope de habilidades nuevas
    assert ok(cliente.get("/v1/preguntas/siguiente?habilidad=manejo_conflicto"), "pregunta")["id"] == ALTERADO_P1["id"]
    assert ok(cliente.get("/v1/preguntas/siguiente?habilidad=gestion_peticiones"), "pregunta")["id"] == HORARIOS["id"]
    assert cliente.get("/v1/preguntas/siguiente?habilidad=No%20Valida").status_code == 422


def test_yo_dominio_con_el_repositorio_del_motor(cliente, repo: RepositorioMotorFalso):  # noqa: F811
    from test_practica import SERVIDOR_USUARIO

    repo.dominio[(SERVIDOR_USUARIO, "empatia")] = EstadoHabilidad(p_dominio=0.96, intentos=12)
    r = ok(cliente.get("/v1/yo/dominio"), "dominio_dimensiones")
    # El repositorio falso tiene las 4 habilidades de la semilla: estratégicas queda sin habilidades, en P(L0).
    tecnica, socio, estrategica = r["dimensiones"]
    assert [h["id"] for h in tecnica["habilidades"]] == ["gestion_peticiones", "lenguaje_claro"]
    assert socio["avance"] == pytest.approx((0.96 + 0.3) / 2, abs=1e-4)
    assert (estrategica["avance"], estrategica["habilidades"]) == (0.3, [])
    assert r["mas_debil"] == "tecnica"

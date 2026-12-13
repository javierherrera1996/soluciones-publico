"""Liga semanal (HAC-41): tabla con ascenso y descenso, jugadores sintéticos y relleno de los grupos."""

from datetime import UTC, date, datetime, timedelta

import pytest

from app.gamificacion.liga import (
    TAMANO_GRUPO,
    Participante,
    Sintetico,
    cupos,
    division_sintetica,
    division_tras,
    relleno,
    tabla,
    xp_sintetica,
)

LUNES = date(2026, 12, 7)
INICIO = datetime(2026, 12, 7, 5, tzinfo=UTC)  # lunes 00:00 en Bogotá


def grupo(n: int, xp=lambda i: 100 - i) -> list[Participante]:
    return [Participante(f"id-{i:02d}", f"Persona {i:02d}", xp(i), False) for i in range(n)]


def zonas(puestos) -> list[str]:
    return [p.zona for p in puestos]


def test_grupo_de_20_en_plata_suben_5_y_bajan_5():
    puestos = tabla(grupo(20), "plata")
    assert [p.posicion for p in puestos] == list(range(1, 21))
    assert zonas(puestos) == ["sube"] * 5 + ["se_queda"] * 10 + ["baja"] * 5


def test_en_bronce_nadie_baja_y_en_diamante_nadie_sube():
    assert "baja" not in zonas(tabla(grupo(20), "bronce"))
    assert "sube" not in zonas(tabla(grupo(20), "diamante"))


def test_sin_xp_no_se_sube_y_un_grupo_pequeno_no_baja():
    puestos = tabla(grupo(6, xp=lambda i: 0), "plata")
    assert set(zonas(puestos)) == {"se_queda"}  # 6 < 8: nadie baja; sin XP nadie sube


def test_empates_por_alias():
    puestos = tabla([Participante("b", "Beatriz", 30, True), Participante("a", "ana", 30, False)], "bronce")
    assert [p.participante.alias for p in puestos] == ["ana", "Beatriz"]


@pytest.mark.parametrize(("n", "k"), [(0, 0), (1, 1), (4, 1), (5, 2), (19, 5), (20, 5)])
def test_cupos(n, k):
    assert cupos(n) == k


def test_division_tras():
    assert division_tras("bronce", "sube") == "plata"
    assert division_tras("bronce", "baja") == "bronce"
    assert division_tras("diamante", "sube") == "diamante"
    assert division_tras("oro", "baja") == "plata"
    assert division_tras("oro", "se_queda") == "oro"


def test_xp_sintetica_es_determinista_y_crece_en_la_semana():
    clave = "c4b1e0f2-0000-4000-8000-000000000001"
    valores = [xp_sintetica(clave, LUNES, "bronce", INICIO + timedelta(hours=h)) for h in range(0, 24 * 8, 12)]
    assert valores[0] == 0
    assert valores == sorted(valores)  # nunca baja
    assert valores[-1] == xp_sintetica(clave, LUNES, "bronce", INICIO + timedelta(days=30))  # tope: la semana completa
    assert xp_sintetica(clave, LUNES, "bronce", INICIO - timedelta(days=1)) == 0


def test_las_divisiones_altas_hacen_mas_xp():
    claves = [f"sintetico-{i}" for i in range(200)]
    fin = INICIO + timedelta(days=7)
    bronce = sum(xp_sintetica(c, LUNES, "bronce", fin) for c in claves)
    diamante = sum(xp_sintetica(c, LUNES, "diamante", fin) for c in claves)
    assert diamante > 2 * bronce


def test_relleno_toma_de_la_misma_division_sin_repetir():
    sinteticos = [Sintetico(f"s-{i:03d}", f"Ejemplo {i}") for i in range(200)]
    uno = relleno(sinteticos, LUNES, "plata", 0, 19)
    assert len(uno) == 19 and len({s.clave for s in uno}) == 19
    assert all(division_sintetica(s.clave, LUNES) == "plata" for s in uno)
    assert relleno(sinteticos, LUNES, "plata", 0, 19) == uno  # determinista
    otro = relleno(sinteticos, LUNES, "plata", 1, 19)
    assert {s.clave for s in otro} != {s.clave for s in uno}
    assert relleno(sinteticos, LUNES, "plata", 0, 0) == []
    pocos = sinteticos[:8]
    assert len(relleno(pocos, LUNES, "oro", 0, TAMANO_GRUPO)) <= 8
    assert relleno([], LUNES, "oro", 0, 5) == []

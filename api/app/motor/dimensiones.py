"""Las tres dimensiones del eje «qué entrena» (SPEC §4, «Dos ejes», y §8.5). Funciones puras.

Cada habilidad pertenece a una sola dimensión (`habilidades.dimension`, migración 0007). El avance de una dimensión
es el promedio de P(L) de todas sus habilidades; una habilidad sin intentos cuenta con P(L0) = 0,30. La dimensión
más débil es la de menor avance y, dentro de ella, la habilidad más débil es la de menor P(L).

Los empates se rompen con un orden fijo: el de las dimensiones (técnicas, socioemocionales, estratégicas) y el de
las habilidades en la tabla del SPEC (`ORDEN_HABILIDADES`); una habilidad que no está en esa tabla va al final, por id.
"""

from collections.abc import Iterable, Mapping

from app.db.modelos import DIMENSION_DE_HABILIDAD, DIMENSIONES
from app.motor.bkt import DECIMALES, P_L0

NOMBRES: dict[str, str] = {"tecnica": "Técnicas", "socioemocional": "Socioemocionales", "estrategica": "Estratégicas"}
ORDEN_DIMENSIONES: dict[str, int] = {d: i for i, d in enumerate(DIMENSIONES)}
# El orden de la tabla del SPEC («Dos ejes»): solo para desempatar.
ORDEN_HABILIDADES: dict[str, int] = {h: i for i, h in enumerate(DIMENSION_DE_HABILIDAD)}


def promedio(valores: Iterable[float]) -> float:
    """El avance de un grupo de habilidades: el promedio de su P(L), con 4 decimales. Sin habilidades, P(L0)."""
    lista = list(valores)
    return round(sum(lista) / len(lista), DECIMALES) if lista else P_L0


def avances(dimension_de: Mapping[str, str], p_de: Mapping[str, float]) -> dict[str, float]:
    """El avance de cada dimensión que tiene al menos una habilidad. `p_de` trae el P(L) de las habilidades que la
    persona ya practicó; las demás cuentan con P(L0)."""
    por_dimension: dict[str, list[float]] = {}
    for h, d in dimension_de.items():
        por_dimension.setdefault(d, []).append(p_de.get(h, P_L0))
    return {d: promedio(ps) for d, ps in por_dimension.items()}


def orden_dimension(dimension: str | None) -> int:
    return ORDEN_DIMENSIONES.get(dimension or "", len(ORDEN_DIMENSIONES))


def orden_habilidad(habilidad: str) -> tuple[int, str]:
    return (ORDEN_HABILIDADES.get(habilidad, len(ORDEN_HABILIDADES)), habilidad)


def de_mas_debil_a_mas_fuerte(avance: Mapping[str, float]) -> list[str]:
    """Las dimensiones de la más débil a la más fuerte; en un empate, en el orden de DIMENSIONES."""
    return sorted(avance, key=lambda d: (avance[d], orden_dimension(d)))


def clave_habilidad(
    habilidad: str, dimension_de: Mapping[str, str], avance: Mapping[str, float], p_de: Mapping[str, float]
) -> tuple:
    """Clave para ordenar habilidades: primero las de la dimensión más débil y, dentro de ella, la de menor P(L).
    Una habilidad sin dimensión conocida cuenta como una dimensión aparte, con su propio P(L) como avance."""
    p = p_de.get(habilidad, P_L0)
    d = dimension_de.get(habilidad)
    return (avance.get(d, p) if d else p, orden_dimension(d), p, *orden_habilidad(habilidad))

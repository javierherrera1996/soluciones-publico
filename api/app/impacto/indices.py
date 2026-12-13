"""Índices de conducta prosocial por persona y ronda (HAC-33, SPEC §8.5).

Parte de las decisiones de `decisiones_confianza` (formas en SPEC §4; 10 fichas por juego):

    dictador:        {"da": 0..10}
    ultimatum:       {"oferta": 0..10, "minimo_aceptable": 0..10}
    confianza:       {"envia": 0..10, "devuelve": {"3": 0..3, "6": 0..6, ..., "30": 0..30}}
    bienes_publicos: {"aporta": 0..10}

Fórmulas (todas de 0 a 1, salvo la confianza neta, de -1 a 1):

    confianza        = enviado / 10
    confiabilidad    = promedio, sobre la tabla de estrategia, de devuelto / (3 × recibido)
                       (la clave k de la tabla ya es lo que llega, 3 × lo enviado: devuelto / k)
    generosidad      = dado en el dictador / 10
    confianza neta   = confianza - generosidad
    equidad          = oferta del ultimátum / 10
    minimo_aceptable = oferta mínima que acepta en el ultimátum / 10
    cooperacion      = aporte en bienes públicos / 10
    prosocialidad    = promedio de generosidad, equidad (la oferta), confiabilidad y cooperación

Un índice que necesita un juego que la persona no jugó en esa ronda queda en None. La prosocialidad exige los
cuatro componentes: un promedio con menos no sería comparable entre personas.
"""

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from typing import Any

FICHAS = 10
MULTIPLICADOR_CONFIANZA = 3  # lo enviado se triplica
MONTOS_RECIBIDOS = tuple(MULTIPLICADOR_CONFIANZA * x for x in range(1, FICHAS + 1))  # 3, 6, ..., 30
TAMANO_GRUPO_BIENES = 4
UMBRAL_BIENES = 20  # si el aporte del grupo llega a 20, se duplica y se reparte igual; si no, se pierde
MULTIPLICADOR_BIENES = 2

RONDAS = ("base", "semana4", "semana8")
JUEGOS = ("dictador", "ultimatum", "confianza", "bienes_publicos")

# Orden en que se muestran y se exportan.
MEDIDAS = (
    "prosocialidad",
    "confianza",
    "confiabilidad",
    "generosidad",
    "confianza_neta",
    "equidad",
    "minimo_aceptable",
    "cooperacion",
)


@dataclass(frozen=True)
class Indices:
    confianza: float | None = None
    confiabilidad: float | None = None
    generosidad: float | None = None
    confianza_neta: float | None = None
    equidad: float | None = None
    minimo_aceptable: float | None = None
    cooperacion: float | None = None
    prosocialidad: float | None = None

    def como_dict(self) -> dict[str, float | None]:
        return asdict(self)


def _fichas(valor: Any, maximo: int = FICHAS) -> float | None:
    """Un número de fichas entre 0 y `maximo`; cualquier otra cosa (texto, bool, fuera de rango) es None."""
    if isinstance(valor, bool) or not isinstance(valor, int | float):
        return None
    if valor != valor or valor < 0 or valor > maximo:  # NaN o fuera de rango
        return None
    return float(valor)


def _proporcion(decision: Mapping[str, Any] | None, campo: str) -> float | None:
    if not isinstance(decision, Mapping):
        return None
    fichas = _fichas(decision.get(campo))
    return None if fichas is None else fichas / FICHAS


def confiabilidad(decision: Mapping[str, Any] | None) -> float | None:
    """Promedio de devuelto / recibido sobre la tabla de estrategia del juego de confianza.

    Acepta `devuelve` (SPEC §4) y, por compatibilidad, `devuelve_por_recibido` (el ejemplo viejo del SPEC §6).
    Una clave que no es un monto válido (3, 6, ..., 30) o un valor fuera de 0..k no cuenta."""
    if not isinstance(decision, Mapping):
        return None
    tabla = decision.get("devuelve", decision.get("devuelve_por_recibido"))
    if not isinstance(tabla, Mapping):
        return None
    fracciones = []
    for clave, devuelto in tabla.items():
        try:
            recibido = int(clave)
        except (TypeError, ValueError):
            continue
        if recibido not in MONTOS_RECIBIDOS:
            continue
        fichas = _fichas(devuelto, recibido)
        if fichas is not None:
            fracciones.append(fichas / recibido)
    return sum(fracciones) / len(fracciones) if fracciones else None


def indices_de(decisiones: Mapping[str, Mapping[str, Any]]) -> Indices:
    """Índices de una persona en una ronda, a partir de sus decisiones por juego ({juego: decision})."""
    confianza = _proporcion(decisiones.get("confianza"), "envia")
    generosidad = _proporcion(decisiones.get("dictador"), "da")
    equidad = _proporcion(decisiones.get("ultimatum"), "oferta")
    minimo = _proporcion(decisiones.get("ultimatum"), "minimo_aceptable")
    cooperacion = _proporcion(decisiones.get("bienes_publicos"), "aporta")
    confiable = confiabilidad(decisiones.get("confianza"))
    neta = confianza - generosidad if confianza is not None and generosidad is not None else None
    componentes = (generosidad, equidad, confiable, cooperacion)
    prosocial = sum(componentes) / 4 if all(c is not None for c in componentes) else None  # type: ignore[misc]
    return Indices(
        confianza=confianza,
        confiabilidad=confiable,
        generosidad=generosidad,
        confianza_neta=neta,
        equidad=equidad,
        minimo_aceptable=minimo,
        cooperacion=cooperacion,
        prosocialidad=prosocial,
    )

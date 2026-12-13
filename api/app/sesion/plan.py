"""El plan de la sesión diaria (SPEC §8.6). Funciones puras: sin base ni reloj.

Tres momentos, y cada uno trabaja una dimensión distinta («la dimensión que toca»):

1. **Reto** (decidir o producir): alterna el tipo con el reto anterior y nunca repite su juego. Toca la dimensión
   más débil que alguno de esos juegos pueda entrenar.
2. **Calentamiento** (rápido): si hay un repaso vencido, la pregunta del Manual sobre esa habilidad (motivo
   «repaso»). Si no, la dimensión más débil que quede. Lo usual es la pregunta del Manual (3 preguntas); a veces
   ¿Qué le faltó? o La fila.
3. **Bonus** (rápido, XP doble): la dimensión que quede. Si puede, otro juego distinto al del calentamiento.

En cada momento, la habilidad es la más débil de la dimensión que toca entre las que el juego entrena, y LinUCB
elige el juego entre los brazos permitidos, con un contexto propio por brazo:

    x = [1, P(L) de la habilidad, días sin practicarla / 30, racha / 30, canal (ventanilla, teléfono, digital)]

(días y racha topan en 30). El tope de habilidades nuevas por día es del selector de preguntas, no del plan.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime

from app.db.modelos import CANALES
from app.motor.bkt import P_L0
from app.motor.dimensiones import avances, de_mas_debil_a_mas_fuerte, orden_habilidad
from app.sesion import linucb
from app.sesion.juegos import BRAZOS, JUEGOS, VENTAJA_CALENTAMIENTO

TOPE_DIAS = 30
DIMENSION_CONTEXTO = 4 + len(CANALES)  # sesgo, P(L), días, racha y el canal en one-hot


@dataclass(frozen=True)
class Persona:
    """Lo que el plan sabe de la persona. `p_de` y `ultima_de` solo traen las habilidades que ya practicó;
    `repasos`, la fecha en que venció el repaso pendiente de cada habilidad dominada que lo tiene."""

    p_de: Mapping[str, float] = field(default_factory=dict)
    ultima_de: Mapping[str, datetime] = field(default_factory=dict)
    repasos: Mapping[str, datetime] = field(default_factory=dict)
    racha: int = 0
    canal: str | None = None
    reto_anterior: str | None = None  # el juego del último reto planeado antes de hoy


@dataclass(frozen=True)
class MomentoPlan:
    momento: str
    juego: str
    habilidad_id: str
    motivo: str  # 'repaso' o 'mas_debil'
    contexto: list[float]
    p_antes: float


def contexto(persona: Persona, habilidad: str, ahora: datetime) -> list[float]:
    """El x de LinUCB para practicar `habilidad` hoy."""
    ultima = persona.ultima_de.get(habilidad)
    dias = TOPE_DIAS if ultima is None else min(max((ahora - ultima).days, 0), TOPE_DIAS)
    canal = [1.0 if persona.canal == c else 0.0 for c in CANALES]
    return [
        1.0,
        round(persona.p_de.get(habilidad, P_L0), 4),
        round(dias / TOPE_DIAS, 4),
        round(min(max(persona.racha, 0), TOPE_DIAS) / TOPE_DIAS, 4),
        *canal,
    ]


def retos_permitidos(anterior: str | None) -> list[str]:
    """Los juegos del reto de hoy: de otro tipo que el anterior (decidir ↔ producir) y nunca el mismo juego."""
    if anterior not in JUEGOS:
        return list(BRAZOS["reto"])
    otro_tipo = [j for j in BRAZOS["reto"] if JUEGOS[j].tipo != JUEGOS[anterior].tipo]
    return otro_tipo or [j for j in BRAZOS["reto"] if j != anterior]


class _Planeador:
    def __init__(self, persona: Persona, dimension_de: Mapping[str, str], brazos: Mapping[tuple[str, str], linucb.Brazo], ahora: datetime):
        self.persona, self.dimension_de, self.brazos, self.ahora = persona, dimension_de, brazos, ahora
        self.p_de = {h: persona.p_de.get(h, P_L0) for h in dimension_de}
        self.ranking = de_mas_debil_a_mas_fuerte(avances(dimension_de, self.p_de))
        self.usadas: list[str] = []

    def mas_debil(self, juego: str, dimension: str | None) -> str | None:
        """La habilidad más débil que `juego` entrena en `dimension` (o en cualquiera, con None)."""
        suyas = [h for h in JUEGOS[juego].habilidades if h in self.dimension_de]
        if dimension is not None:
            suyas = [h for h in suyas if self.dimension_de[h] == dimension]
        return min(suyas, key=lambda h: (self.p_de[h], *orden_habilidad(h))) if suyas else None

    def momento(self, momento: str, permitidos: list[str], evitar: str | None = None, ventaja: dict | None = None) -> MomentoPlan:
        """La dimensión que toca (la más débil sin cubrir que alguno de los permitidos entrene), la habilidad más
        débil de cada juego en ella y el juego que elige LinUCB."""
        orden = [d for d in self.ranking if d not in self.usadas] + [d for d in self.ranking if d in self.usadas]
        candidatos: dict[str, str] = {}
        for d in orden:
            candidatos = {j: h for j in permitidos if (h := self.mas_debil(j, d)) is not None}
            if candidatos:
                break
        if not candidatos:  # ninguno entrena una dimensión conocida: la más débil que entrene cada uno
            candidatos = {j: h for j in permitidos if (h := self.mas_debil(j, None)) is not None}
        if evitar in candidatos and len(candidatos) > 1:
            del candidatos[evitar]
        contextos = {j: contexto(self.persona, h, self.ahora) for j, h in candidatos.items()}
        suyos = {j: b for (m, j), b in self.brazos.items() if m == momento}
        juego = linucb.elegir(contextos, suyos, ventaja=ventaja).brazo
        habilidad = candidatos[juego]
        self.usadas.append(self.dimension_de[habilidad])
        return MomentoPlan(momento, juego, habilidad, "mas_debil", contextos[juego], self.p_de[habilidad])

    def repaso(self) -> MomentoPlan | None:
        vencidos = [h for h in self.persona.repasos if h in self.dimension_de]
        if not vencidos:
            return None
        h = min(vencidos, key=lambda h: (self.persona.repasos[h], self.p_de[h], h))
        self.usadas.append(self.dimension_de[h])
        return MomentoPlan("calentamiento", "pregunta_manual", h, "repaso", contexto(self.persona, h, self.ahora), self.p_de[h])


def planear(
    persona: Persona,
    dimension_de: Mapping[str, str],
    brazos: Mapping[tuple[str, str], linucb.Brazo],
    ahora: datetime,
) -> list[MomentoPlan]:
    """El plan del día, en el orden calentamiento, reto, bonus. `dimension_de` trae todas las habilidades de la
    tabla `habilidades`; `brazos`, el estado de LinUCB por (momento, juego)."""
    if not dimension_de:
        raise ValueError("Sin habilidades no hay plan.")
    p = _Planeador(persona, dimension_de, brazos, ahora)
    reto = p.momento("reto", retos_permitidos(persona.reto_anterior))
    calentamiento = p.repaso() or p.momento("calentamiento", list(BRAZOS["calentamiento"]), ventaja=VENTAJA_CALENTAMIENTO)
    bonus = p.momento("bonus", list(BRAZOS["bonus"]), evitar=calentamiento.juego)
    return [calentamiento, reto, bonus]

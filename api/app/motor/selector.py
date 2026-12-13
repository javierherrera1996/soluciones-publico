"""Selección de la siguiente pregunta (SPEC §8.3, sprint 3). Funciones puras: reciben el estado y el reloj.

En este orden:

1. **Nunca repite** una pregunta respondida en los últimos 7 días.
2. **Repaso:** si alguna habilidad dominada tiene un repaso vencido (1, 3, 7 y 90 días después de dominarla,
   según `MOTOR_DIAS_REPASO`) y la persona no ha respondido preguntas de esa habilidad desde entonces, va
   primero; si hay varias, la más atrasada. Prefiere preguntas que la persona ya había respondido: el repaso
   mide si recuerda lo que aprendió (el de 90 días es la «Recordación a 3 meses»).
3. **Preferida** (opcional, `?habilidad=` de la sesión diaria): si la habilidad que pide el plan tiene preguntas
   disponibles y se puede practicar hoy, va ella, con la pregunta más cercana a 0,7.
4. **Desafío:** la dimensión más débil (promedio de P(L) de sus habilidades, §8.5) y, dentro de ella, la
   habilidad con menor P(L); en ella, la pregunta con `p_acierto` más cercano a 0,7, así que queda en la zona de
   0,6 a 0,8 siempre que haya una. Sin `dimension_de`, solo cuenta el P(L) de cada habilidad (como en el sprint 3).
   Una habilidad nueva (sin intentos) entra solo si hoy (hora de Bogotá) no empezó ya `nuevas_por_dia`
   (`MOTOR_HABILIDADES_NUEVAS_POR_DIA`, 1 por defecto); con `nuevas_por_dia=None` no hay tope.
5. **Sin habilidad:** si no queda ninguna de las anteriores, las preguntas que no entrenan una habilidad del motor
   (`habilidad_id` null), con `theta = 0`.
6. **Repetir** (solo con `repetir_si_no_hay`, para la cuenta demo): si nada de lo anterior queda, la pregunta que
   respondió hace más tiempo, aunque haya sido esta semana.

Si nada queda (todo respondido en la semana, o solo habilidades nuevas y ya empezó las del día), devuelve None.
Los empates se rompen por id, para que el resultado no dependa del orden de llegada.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Literal

from app.motor.bkt import P_L0
from app.motor.config import DIAS_REPASO, HABILIDADES_NUEVAS_POR_DIA
from app.motor.dimensiones import avances, clave_habilidad
from app.motor.elo import p_acierto
from app.practica.racha import hoy_en_bogota

DIAS_SIN_REPETIR = 7
OBJETIVO = 0.7
ZONA = (0.6, 0.8)  # zona de desafío: 0,6 ≤ p_acierto ≤ 0,8

Motivo = Literal["repaso", "desafio", "sin_habilidad", "repetida"]


@dataclass(frozen=True)
class Candidata:
    """Una pregunta aprobada, con lo que el selector necesita de ella."""

    id: str
    habilidad_id: str | None
    dificultad_b: float = 0.0


@dataclass(frozen=True)
class EstadoHabilidad:
    """Una fila de `dominio`. Sin fila, la habilidad está como al principio."""

    p_dominio: float = P_L0
    theta: float = 0.0
    intentos: int = 0
    dominada_en: datetime | None = None


@dataclass(frozen=True)
class FilaHistorial:
    """Las respuestas de la persona a una pregunta: la primera y la última."""

    pregunta_id: str
    habilidad_id: str | None
    primera: datetime
    ultima: datetime


@dataclass(frozen=True)
class Historial:
    ultima_por_pregunta: dict[str, datetime] = field(default_factory=dict)
    ultima_por_habilidad: dict[str, datetime] = field(default_factory=dict)
    primera_por_habilidad: dict[str, datetime] = field(default_factory=dict)

    @classmethod
    def desde(cls, filas: Iterable[FilaHistorial]) -> "Historial":
        por_pregunta: dict[str, datetime] = {}
        ultima: dict[str, datetime] = {}
        primera: dict[str, datetime] = {}
        for f in filas:
            por_pregunta[f.pregunta_id] = max(f.ultima, por_pregunta.get(f.pregunta_id, f.ultima))
            if f.habilidad_id is not None:
                ultima[f.habilidad_id] = max(f.ultima, ultima.get(f.habilidad_id, f.ultima))
                primera[f.habilidad_id] = min(f.primera, primera.get(f.habilidad_id, f.primera))
        return cls(por_pregunta, ultima, primera)

    def vista_hace_poco(self, pregunta_id: str, ahora: datetime, dias: int = DIAS_SIN_REPETIR) -> bool:
        ultima = self.ultima_por_pregunta.get(pregunta_id)
        return ultima is not None and ahora - ultima < timedelta(days=dias)


@dataclass(frozen=True)
class Eleccion:
    pregunta_id: str
    habilidad_id: str | None
    p_acierto: float
    motivo: Motivo
    repaso_dias: int | None = None

    @property
    def en_zona(self) -> bool:
        return ZONA[0] <= self.p_acierto <= ZONA[1]


def repaso_pendiente(
    dominada_en: datetime | None,
    ultima_en_habilidad: datetime | None,
    ahora: datetime,
    dias: Iterable[int] = DIAS_REPASO,
) -> int | None:
    """El repaso vencido más reciente (en días desde que dominó) que la persona todavía no ha hecho, o None.

    Un repaso se hace respondiendo cualquier pregunta de la habilidad después de su fecha; si se saltó varios,
    una respuesta los cubre todos."""
    if dominada_en is None:
        return None
    vencidos = [d for d in sorted(dias) if dominada_en + timedelta(days=d) <= ahora]
    if not vencidos:
        return None
    d = vencidos[-1]
    hecho = ultima_en_habilidad is not None and ultima_en_habilidad >= dominada_en + timedelta(days=d)
    return None if hecho else d


def _mejor(preguntas: list[Candidata], theta: float, ya_vistas: dict[str, datetime] | None = None) -> Candidata:
    """La de p_acierto más cercano a 0,7; con `ya_vistas`, primero las que la persona ya respondió alguna vez."""

    def clave(c: Candidata) -> tuple:
        nunca_vista = ya_vistas is not None and c.id not in ya_vistas
        return (nunca_vista, abs(p_acierto(theta, c.dificultad_b) - OBJETIVO), c.id)

    return min(preguntas, key=clave)


def elegir(
    candidatas: Iterable[Candidata],
    estados: dict[str, EstadoHabilidad],
    historial: Historial,
    ahora: datetime,
    dias_repaso: Iterable[int] = DIAS_REPASO,
    nuevas_por_dia: int | None = HABILIDADES_NUEVAS_POR_DIA,
    repetir_si_no_hay: bool = False,
    dimension_de: Mapping[str, str] | None = None,
    preferida: str | None = None,
) -> Eleccion | None:
    """La siguiente pregunta para la persona, o None si ninguna cumple las reglas (ver el docstring del módulo).

    `dimension_de` (habilidad → dimensión, todas las de la tabla `habilidades`) activa el desafío por dimensión;
    `preferida` es la habilidad que pide la sesión diaria."""
    candidatas = list(candidatas)
    eleccion = _elegir_sin_repetir(
        candidatas, estados, historial, ahora, dias_repaso, nuevas_por_dia, dimension_de, preferida
    )
    vistas = [c for c in candidatas if c.id in historial.ultima_por_pregunta]  # las nuevas siguen con su tope
    if eleccion is None and repetir_si_no_hay and vistas:
        c = min(vistas, key=lambda c: (historial.ultima_por_pregunta[c.id], c.id))
        theta = estados.get(c.habilidad_id, EstadoHabilidad()).theta if c.habilidad_id else 0.0
        eleccion = Eleccion(c.id, c.habilidad_id, p_acierto(theta, c.dificultad_b), "repetida")
    return eleccion


def _elegir_sin_repetir(
    candidatas: list[Candidata],
    estados: dict[str, EstadoHabilidad],
    historial: Historial,
    ahora: datetime,
    dias_repaso: Iterable[int],
    nuevas_por_dia: int | None,
    dimension_de: Mapping[str, str] | None = None,
    preferida: str | None = None,
) -> Eleccion | None:
    por_habilidad: dict[str | None, list[Candidata]] = {}
    for c in candidatas:
        if not historial.vista_hace_poco(c.id, ahora):
            por_habilidad.setdefault(c.habilidad_id, []).append(c)
    sin_habilidad = por_habilidad.pop(None, [])
    estado = {h: estados.get(h, EstadoHabilidad()) for h in por_habilidad}

    def elegida(h: str | None, motivo: Motivo, repaso: int | None = None, ya_vistas=None) -> Eleccion:
        theta = estado[h].theta if h is not None else 0.0
        c = _mejor(por_habilidad[h] if h is not None else sin_habilidad, theta, ya_vistas)
        return Eleccion(c.id, h, p_acierto(theta, c.dificultad_b), motivo, repaso)

    # 2. Repaso: el más atrasado primero.
    repasos = []
    for h, e in estado.items():
        d = repaso_pendiente(e.dominada_en, historial.ultima_por_habilidad.get(h), ahora, dias_repaso)
        if d is not None:
            repasos.append((e.dominada_en + timedelta(days=d), e.p_dominio, h, d))
    if repasos:
        _, _, h, d = min(repasos)
        return elegida(h, "repaso", d, historial.ultima_por_pregunta)

    # Tope de habilidades nuevas por día (hora de Bogotá), para la preferida y el desafío.
    hoy = hoy_en_bogota(ahora)
    empezadas_hoy = {h for h, t in historial.primera_por_habilidad.items() if hoy_en_bogota(t) == hoy}
    puede_empezar = nuevas_por_dia is None or len(empezadas_hoy) < nuevas_por_dia

    def practicada(h: str) -> bool:
        return estado[h].intentos > 0 or h in historial.primera_por_habilidad

    permitidas = [h for h in estado if practicada(h) or puede_empezar]

    # 3. La habilidad que pide la sesión diaria, si se puede.
    if preferida is not None and preferida in permitidas:
        return elegida(preferida, "desafio")

    # 4. Desafío: la dimensión más débil y, en ella, la habilidad con menor P(L).
    if permitidas:
        if dimension_de:
            p_de = {h: e.p_dominio for h, e in estados.items()}
            avance = avances(dimension_de, p_de)
            h = min(permitidas, key=lambda h: clave_habilidad(h, dimension_de, avance, p_de))
        else:
            h = min(permitidas, key=lambda h: (estado[h].p_dominio, h))
        return elegida(h, "desafio")

    # 5. Preguntas sin habilidad del motor.
    if sin_habilidad:
        return elegida(None, "sin_habilidad")
    return None

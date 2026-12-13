"""Rondas de los juegos de confianza: no es diario (PRD, «Cómo funciona en la app»). Funciones puras.

- `base`: la primera vez. Su fecha es el día (en Bogotá) de la primera decisión de la línea base.
- `semana4` y `semana8`: abren 28 y 56 días después de esa fecha.
- Una ronda está abierta desde que abre hasta que abre la siguiente; si la persona no terminó sus cuatro juegos, los
  que faltaron quedan sin jugar (la ronda pasa a «cerrada»). Mientras no haya línea base, solo está abierta `base`.
- La cuenta demo (`es_demo`) puede jugar cualquier ronda en cualquier momento y repetir un juego, para mostrarlo.

Los resultados se ven al día siguiente de decidir (en hora de Bogotá); los de la cuenta demo, al instante.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Literal

from app.confianza.juegos import JUEGOS
from app.practica.racha import ZONA_BOGOTA

Ronda = Literal["base", "semana4", "semana8"]
RONDAS: tuple[Ronda, ...] = ("base", "semana4", "semana8")
DIAS_DESDE_BASE: dict[str, int] = {"base": 0, "semana4": 28, "semana8": 56}
NOMBRES_RONDA = {"base": "Línea base", "semana4": "Semana 4", "semana8": "Semana 8"}
EstadoRonda = Literal["abierta", "completa", "proxima", "cerrada"]


@dataclass(frozen=True)
class InfoRonda:
    ronda: str
    estado: EstadoRonda
    abre: date | None  # None: todavía no se sabe (sin línea base) o es la base sin jugar


def inicio_del_dia(dia: date) -> datetime:
    """Las 00:00 de ese día en Bogotá, con zona horaria."""
    return datetime.combine(dia, time.min, tzinfo=ZONA_BOGOTA)


def dia_en_bogota(instante: datetime) -> date:
    return instante.astimezone(ZONA_BOGOTA).date()


def resultado_desde(decidido: datetime, es_demo: bool) -> date:
    """El día en que se puede ver el resultado de una decisión: al día siguiente; la demo, el mismo día."""
    dia = dia_en_bogota(decidido)
    return dia if es_demo else dia + timedelta(days=1)


def lista_para_pagar(decidido: datetime, ahora: datetime, es_demo: bool) -> bool:
    """Si ya se puede emparejar y pagar la decisión: desde el día siguiente (la demo, al instante)."""
    return es_demo or dia_en_bogota(decidido) < dia_en_bogota(ahora)


def calcular_rondas(
    fecha_base: date | None, hechos: dict[str, set[str]], hoy: date, es_demo: bool
) -> tuple[list[InfoRonda], str | None]:
    """El estado de cada ronda y la ronda en que la persona puede jugar hoy (None si ninguna)."""
    todos = set(JUEGOS)
    completa = {r: todos <= hechos.get(r, set()) for r in RONDAS}

    if es_demo:
        rondas = [InfoRonda(r, "completa" if completa[r] else "abierta", None) for r in RONDAS]
        disponible = next((r for r in RONDAS if not completa[r]), RONDAS[0])  # todo jugado: vuelve a empezar
        return rondas, disponible

    if fecha_base is None:
        rondas = [InfoRonda("base", "abierta", None)]
        rondas += [InfoRonda(r, "proxima", None) for r in RONDAS[1:]]
        return rondas, "base"

    abre = {r: fecha_base + timedelta(days=DIAS_DESDE_BASE[r]) for r in RONDAS}
    actual = ([r for r in RONDAS if abre[r] <= hoy] or ["base"])[-1]  # una base «futura» (relojes) es la base
    rondas = []
    for r in RONDAS:
        if completa[r]:
            estado: EstadoRonda = "completa"
        elif r == actual:
            estado = "abierta"
        elif abre[r] > hoy:
            estado = "proxima"
        else:
            estado = "cerrada"
        rondas.append(InfoRonda(r, estado, abre[r]))
    disponible = actual if not completa[actual] else None
    return rondas, disponible

"""Emparejamiento asíncrono y anónimo (PRD, «Cómo funciona en la app»). Funciones puras: la base la pone el servicio.

Para pagar una decisión se eligen sus contrapartes (1 en dictador, ultimátum y confianza; 3 en bienes públicos), en
este orden de preferencia:

1. **Colegas con decisión pendiente** (de otra entidad, misma ronda, listas para pagar y sin resultado): se emparejan
   en los dos sentidos, así que también se les paga a ellos con esta decisión.
2. **Colegas ya pagados** (de otra entidad, misma ronda): su decisión cuenta para esta persona; su propio pago no
   cambia, porque ya lo recibieron.
3. **Jugadores sintéticos** (`servidores.sintetico` o `decisiones_confianza.sintetico`), primero de la misma ronda.
4. **Respaldo:** si la base no tiene ni colegas ni sintéticos, una decisión sintética generada en el momento
   (`juegos.decision_sintetica`).

Nunca se empareja a nadie consigo mismo ni con alguien de su misma entidad (si una de las dos entidades no se conoce,
cuenta como otra). Las decisiones de la cuenta demo no son contraparte de nadie: el jurado puede jugar muchas veces.
Dentro de cada grupo el orden es al azar, con una semilla fija por decisión: repetir el cálculo da lo mismo.
"""

import random
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

from app.confianza.juegos import NUMERO_DE_CONTRAPARTES, decision_sintetica


@dataclass(frozen=True)
class Jugada:
    """Una decisión guardada, con lo que hace falta para emparejarla."""

    id: int | None  # None: jugador sintético de respaldo (no está en la base)
    servidor_id: UUID | None
    entidad_id: UUID | None
    ronda: str
    juego: str
    decision: dict[str, Any] = field(hash=False)
    sintetico: bool
    pagada: bool = False  # ya tiene fila en resultados_confianza
    lista: bool = False  # ya se puede pagar (hecha antes de hoy); lo calcula el servicio con el reloj
    es_demo: bool = False
    creado: datetime | None = field(default=None, compare=False)


@dataclass(frozen=True)
class Emparejamiento:
    propia: Jugada
    contrapartes: list[Jugada]
    mutuas: list[Jugada]  # contrapartes que también se pagan ahora, con este mismo grupo


def otra_entidad(a: Jugada, b: Jugada) -> bool:
    return a.entidad_id is None or b.entidad_id is None or a.entidad_id != b.entidad_id


def semilla(jugada: Jugada) -> random.Random:
    return random.Random(f"confianza-{jugada.id}")


def _barajar(jugadas: list[Jugada], rng: random.Random) -> list[Jugada]:
    ordenadas = sorted(jugadas, key=lambda j: (j.id is None, j.id or 0))  # orden fijo antes de barajar
    rng.shuffle(ordenadas)
    return ordenadas


def elegir_contrapartes(propia: Jugada, candidatas: list[Jugada], ocupadas: set[int] | None = None) -> Emparejamiento:
    """Las contrapartes de `propia` entre `candidatas` (decisiones del mismo juego). `ocupadas`: ids que ya se pagaron
    en esta misma corrida y no se deben volver a pagar como mutuas."""
    ocupadas = ocupadas or set()
    rng = semilla(propia)
    faltan = NUMERO_DE_CONTRAPARTES[propia.juego]
    validas = [
        c
        for c in candidatas
        if c.juego == propia.juego
        and c.id != propia.id
        and not c.es_demo
        and (c.sintetico or (c.servidor_id != propia.servidor_id and otra_entidad(propia, c)))
    ]
    reales = [c for c in validas if not c.sintetico and c.ronda == propia.ronda]
    pendientes = [c for c in reales if not c.pagada and c.lista and c.id not in ocupadas and not propia.es_demo]
    pagadas = [c for c in reales if c not in pendientes]
    sinteticas = [c for c in validas if c.sintetico]
    grupos = (
        pendientes,
        pagadas,
        [c for c in sinteticas if c.ronda == propia.ronda],
        [c for c in sinteticas if c.ronda != propia.ronda],
    )

    elegidas: list[Jugada] = []
    for grupo in grupos:
        for c in _barajar(grupo, rng):
            if len(elegidas) == faltan:
                break
            if all(c.servidor_id is None or c.servidor_id != e.servidor_id for e in elegidas):  # una por persona
                elegidas.append(c)
    while len(elegidas) < faltan:
        elegidas.append(
            Jugada(None, None, None, propia.ronda, propia.juego, decision_sintetica(propia.juego, rng), sintetico=True)
        )
    mutuas = [c for c in elegidas if c in pendientes]
    return Emparejamiento(propia, elegidas, mutuas)


def tipo_de_contraparte(contrapartes: list[Jugada]) -> str:
    """colega, sintetico o mixto (bienes públicos con colegas y sintéticos): la pantalla lo dice, sin engaño."""
    sinteticas = sum(c.sintetico for c in contrapartes)
    if sinteticas == 0:
        return "colega"
    return "sintetico" if sinteticas == len(contrapartes) else "mixto"

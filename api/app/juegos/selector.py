"""Qué caso de un juego sigue (funciones puras), con las mismas ideas del selector de preguntas (SPEC §8.3).

1. Solo casos aprobados del juego. Si llega `?habilidad=`, solo los que la entrenan (si no hay ninguno, todos).
   Si no llega, la habilidad del juego con menor P(L) de la persona.
2. Sin repetir un caso en 7 días. La cuenta demo sí repite cuando se le acaban (el más antiguo primero), para que
   la demo nunca se quede sin juego.
3. Entre los que quedan, el de probabilidad de acierto (Elo: theta de la habilidad y dificultad del caso) más
   cercana a 0,7: la zona de desafío. Empates, por id.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.motor.elo import p_acierto
from app.motor.selector import DIAS_SIN_REPETIR, OBJETIVO, EstadoHabilidad


@dataclass(frozen=True)
class ItemCandidato:
    id: str
    habilidades: tuple[str, ...]
    dificultad_b: float = 0.0


def habilidad_foco(items: Sequence[ItemCandidato], estados: Mapping[str, EstadoHabilidad]) -> str | None:
    """La habilidad que cubren los casos y que la persona domina menos (sin fila en `dominio`, P(L0))."""
    cubiertas = sorted({h for i in items for h in i.habilidades})
    if not cubiertas:
        return None
    return min(cubiertas, key=lambda h: (estados.get(h, EstadoHabilidad()).p_dominio, h))


def elegir_item(
    items: Sequence[ItemCandidato],
    estados: Mapping[str, EstadoHabilidad],
    ultima_vez: Mapping[str, datetime],
    ahora: datetime,
    es_demo: bool,
    habilidad: str | None = None,
) -> str | None:
    """El id del caso que sigue, o None si por hoy no queda ninguno."""
    if not items:
        return None
    if habilidad is not None:
        con_habilidad = [i for i in items if habilidad in i.habilidades]
        if con_habilidad:
            items = con_habilidad
        else:
            habilidad = None
    if habilidad is None:
        habilidad = habilidad_foco(items, estados)
    limite = ahora - timedelta(days=DIAS_SIN_REPETIR)
    libres = [i for i in items if ultima_vez.get(i.id) is None or ultima_vez[i.id] < limite]
    if not libres:
        if not es_demo:
            return None
        return min(items, key=lambda i: (ultima_vez.get(i.id, ahora), i.id)).id
    enfocados = [i for i in libres if habilidad in i.habilidades] or libres
    theta = estados.get(habilidad or "", EstadoHabilidad()).theta
    return min(enfocados, key=lambda i: (abs(p_acierto(theta, i.dificultad_b) - OBJETIVO), i.id)).id

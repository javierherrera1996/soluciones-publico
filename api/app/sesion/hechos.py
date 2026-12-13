"""Qué momentos del plan de hoy ya se hicieron, según los eventos del día (hora de Bogotá). Funciones puras.

- `juego_completado` (lo registra cada juego, contrato común): con `datos.momento`, marca ese momento; sin él,
  marca el primer momento pendiente con ese `datos.juego`. Cada evento cuenta una sola vez.
- `respuesta_pregunta` (POST /v1/preguntas/{id}/respuesta): cada 3 respuestas sueltas marcan un momento pendiente
  de pregunta del Manual. Las respuestas que ya cubrió un `juego_completado` de la pregunta del Manual no cuentan
  dos veces.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.sesion.juegos import JUEGOS, MOMENTOS

EVENTO_JUEGO = "juego_completado"
EVENTO_PREGUNTA = "respuesta_pregunta"
TIPOS = (EVENTO_JUEGO, EVENTO_PREGUNTA)


@dataclass(frozen=True)
class EventoDia:
    tipo: str
    creado: datetime
    datos: Mapping[str, Any] = field(default_factory=dict)


def momentos_hechos(plan: Mapping[str, str], eventos: Iterable[EventoDia]) -> dict[str, datetime]:
    """Para cada momento hecho, cuándo. `plan` es momento → juego (solo los momentos del plan)."""
    hechos: dict[str, datetime] = {}
    sueltas: list[datetime] = []
    cubiertas = 0
    for e in sorted(eventos, key=lambda e: e.creado):
        if e.tipo == EVENTO_PREGUNTA:
            sueltas.append(e.creado)
            continue
        if e.tipo != EVENTO_JUEGO:
            continue
        juego, momento = e.datos.get("juego"), e.datos.get("momento")
        if momento not in plan or momento in hechos:
            momento = next((m for m in MOMENTOS if plan.get(m) == juego and m not in hechos), None)
        if momento is None:
            continue
        hechos[momento] = e.creado
        if plan[momento] == "pregunta_manual":
            total = e.datos.get("total")
            cubiertas += total if isinstance(total, int) and total > 0 else JUEGOS["pregunta_manual"].preguntas
    # Las respuestas sueltas que sobran, de a 3, completan los momentos de pregunta del Manual pendientes.
    libres = sueltas[min(cubiertas, len(sueltas)) :]
    por_momento = JUEGOS["pregunta_manual"].preguntas
    for m in MOMENTOS:
        if plan.get(m) == "pregunta_manual" and m not in hechos and len(libres) >= por_momento:
            hechos[m] = libres[por_momento - 1]
            libres = libres[por_momento:]
    return hechos

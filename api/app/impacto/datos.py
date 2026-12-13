"""Lectura de la base para el panel de impacto (HAC-33 a HAC-36): una persona por servidor que jugó al menos un
juego de confianza, con sus decisiones, su práctica completada y su dominio. Solo la usa el panel agregado.

La práctica (D) son los eventos `juego_completado` y `respuesta_pregunta` de `eventos`: los de una persona real
salen de su perfil (`perfiles.servidor_id`); los sintéticos no tienen perfil (no tienen cuenta), así que sus
eventos van con `perfil_id` nulo y `datos = {"servidor_id": ..., "sintetico": true}`. `inicios_practica` queda
como registro del origen (pop-up o botón) y no entra en D: no todo inicio termina en una práctica completa."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import modelos as m

Fuente = Literal["todos", "sinteticos", "reales"]
TIPOS_PRACTICA = ("juego_completado", "respuesta_pregunta")
FUENTES: tuple[Fuente, ...] = ("todos", "sinteticos", "reales")


@dataclass
class Persona:
    id: UUID
    entidad: str | None
    canal: str | None
    z: bool | None  # pop_up_asignado; None = aún sin sortear
    sintetico: bool
    decisiones: dict[str, dict[str, dict[str, Any]]] = field(default_factory=dict)  # ronda -> juego -> decision
    momentos: dict[str, datetime] = field(default_factory=dict)  # ronda -> primera decisión de esa ronda
    practicas: list[datetime] = field(default_factory=list)  # cuándo completó cada práctica (D)
    fotos: dict[str, dict[str, float]] = field(default_factory=dict)  # ronda -> habilidad -> P(L)
    dominio: dict[str, float] = field(default_factory=dict)  # habilidad -> P(L) de hoy


def en_utc(momento: datetime) -> datetime:
    """SQLite devuelve fechas sin zona; Postgres, con zona. Todo se compara en UTC."""
    return momento.replace(tzinfo=UTC) if momento.tzinfo is None else momento.astimezone(UTC)


def _por_servidor(filas: Iterable[Any]) -> dict[UUID, list[Any]]:
    grupos: dict[UUID, list[Any]] = {}
    for fila in filas:
        grupos.setdefault(fila[0], []).append(fila)
    return grupos


def _servidor_sintetico(datos: Any) -> UUID | None:
    """El servidor de un evento sintético (sin perfil): `datos.servidor_id` con `datos.sintetico = true`."""
    if not isinstance(datos, dict) or datos.get("sintetico") is not True:
        return None
    try:
        return UUID(str(datos.get("servidor_id")))
    except ValueError:
        return None


def cargar(sesion: Session, fuente: Fuente = "todos") -> list[Persona]:
    """Personas que jugaron al menos un juego de confianza, según la fuente (todos, solo sintéticos o solo reales)."""
    con_decisiones = select(m.DecisionConfianza.servidor_id).distinct()
    consulta = (
        select(m.Servidor.id, m.Entidad.nombre, m.Servidor.canal, m.Servidor.pop_up_asignado, m.Servidor.sintetico)
        .outerjoin(m.Entidad, m.Entidad.id == m.Servidor.entidad_id)
        .where(m.Servidor.id.in_(con_decisiones))
    )
    if fuente == "sinteticos":
        consulta = consulta.where(m.Servidor.sintetico.is_(True))
    elif fuente == "reales":
        consulta = consulta.where(m.Servidor.sintetico.is_(False))
    personas = {
        fila[0]: Persona(id=fila[0], entidad=fila[1], canal=fila[2], z=fila[3], sintetico=bool(fila[4]))
        for fila in sesion.execute(consulta)
    }
    if not personas:
        return []
    ids = list(personas)

    decisiones = sesion.execute(
        select(
            m.DecisionConfianza.servidor_id,
            m.DecisionConfianza.ronda,
            m.DecisionConfianza.juego,
            m.DecisionConfianza.decision,
            m.DecisionConfianza.creado,
        ).where(m.DecisionConfianza.servidor_id.in_(ids))
    )
    for servidor_id, ronda, juego, decision, creado in decisiones:
        persona = personas[servidor_id]
        persona.decisiones.setdefault(ronda, {})[juego] = decision if isinstance(decision, dict) else {}
        momento = en_utc(creado)
        if ronda not in persona.momentos or momento < persona.momentos[ronda]:
            persona.momentos[ronda] = momento

    practicas: dict[UUID, list[datetime]] = {}
    de_perfiles = sesion.execute(
        select(m.Perfil.servidor_id, m.Evento.creado)
        .join(m.Perfil, m.Perfil.id == m.Evento.perfil_id)
        .where(m.Evento.tipo.in_(TIPOS_PRACTICA), m.Perfil.servidor_id.in_(ids))
    )
    for servidor_id, filas in _por_servidor(de_perfiles).items():
        practicas.setdefault(servidor_id, []).extend(en_utc(f[1]) for f in filas)
    if any(p.sintetico for p in personas.values()):
        sin_perfil = sesion.execute(
            select(m.Evento.datos, m.Evento.creado).where(m.Evento.perfil_id.is_(None), m.Evento.tipo.in_(TIPOS_PRACTICA))
        )
        for datos, creado in sin_perfil:
            servidor_id = _servidor_sintetico(datos)
            if servidor_id in personas and personas[servidor_id].sintetico:
                practicas.setdefault(servidor_id, []).append(en_utc(creado))
    for servidor_id, momentos in practicas.items():
        personas[servidor_id].practicas = sorted(momentos)

    fotos = sesion.execute(
        select(m.FotoDominio.servidor_id, m.FotoDominio.ronda, m.FotoDominio.habilidad_id, m.FotoDominio.p_dominio)
        .where(m.FotoDominio.servidor_id.in_(ids))
    )
    for servidor_id, ronda, habilidad, p in fotos:
        personas[servidor_id].fotos.setdefault(ronda, {})[habilidad] = float(p)

    dominio = sesion.execute(
        select(m.Dominio.servidor_id, m.Dominio.habilidad_id, m.Dominio.p_dominio).where(m.Dominio.servidor_id.in_(ids))
    )
    for servidor_id, habilidad, p in dominio:
        personas[servidor_id].dominio[habilidad] = float(p)

    return list(personas.values())

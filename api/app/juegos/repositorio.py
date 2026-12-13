"""Acceso a la base de los juegos sin IA: `juegos_items`, `juegos_respuestas` y, para la lección de Pregunta del
Manual, `respuestas_preguntas`.

Envuelve al repositorio del motor (misma sesión, misma transacción): el servidor de la persona, `dominio` para
`registrar_aciertos` y `eventos` para `juego_completado` salen de ahí. En las pruebas se reemplaza por uno en
memoria con los mismos métodos. Nada aquí confirma salvo `confirmar()`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import Depends
from sqlalchemy import func, insert, select
from sqlalchemy.orm import Session

from app.db.modelos import JuegoItem, JuegoRespuesta, Pregunta, RespuestaPregunta
from app.db.sesion import obtener_sesion
from app.juegos.selector import ItemCandidato
from app.motor.repositorio import RepositorioMotor
from app.motor.selector import EstadoHabilidad

APROBADO = "aprobado"
JUEGOS_RESPUESTAS = JuegoRespuesta.__table__


@dataclass(frozen=True)
class RespuestaLeccion:
    """La primera respuesta de la persona a una pregunta de la lección."""

    pregunta_id: str
    habilidad_id: str | None
    correcta: bool


class RepositorioJuegos:
    def __init__(self, sesion: Session):
        self.sesion = sesion
        self.motor = RepositorioMotor(sesion)

    # Lo del motor (mismo servidor, mismo dominio, mismos eventos) --------------------------------

    def servidor_de(self, perfil_id: UUID, bloquear: bool = False) -> UUID | None:
        return self.motor.servidor_de(perfil_id, bloquear)

    def crear_servidor(self, perfil_id: UUID, alias: str) -> UUID:
        return self.motor.crear_servidor(perfil_id, alias)

    def estados(self, servidor_id: UUID) -> dict[str, EstadoHabilidad]:
        return self.motor.estados(servidor_id)

    def estado_para_actualizar(self, servidor_id: UUID, habilidad_id: str) -> EstadoHabilidad:
        return self.motor.estado_para_actualizar(servidor_id, habilidad_id)

    def guardar_estado(self, servidor_id: UUID, habilidad_id: str, estado: EstadoHabilidad, ahora: datetime) -> None:
        self.motor.guardar_estado(servidor_id, habilidad_id, estado, ahora)

    def registrar_evento(self, perfil_id: UUID, tipo: str, datos: dict[str, Any], creado: datetime) -> None:
        self.motor.registrar_evento(perfil_id, tipo, datos, creado)

    def confirmar(self) -> None:
        self.motor.confirmar()

    # Casos ---------------------------------------------------------------------------------------

    def candidatos(self, juego: str) -> list[ItemCandidato]:
        consulta = select(JuegoItem.id, JuegoItem.habilidades, JuegoItem.dificultad_b).where(
            JuegoItem.juego == juego, JuegoItem.estado == APROBADO
        )
        return [ItemCandidato(id_, tuple(h), float(b)) for id_, h, b in self.sesion.execute(consulta).all()]

    def item(self, juego: str, item_id: str) -> dict[str, Any] | None:
        """El contenido completo de un caso aprobado del juego, o None."""
        consulta = select(JuegoItem.contenido).where(
            JuegoItem.id == item_id, JuegoItem.juego == juego, JuegoItem.estado == APROBADO
        )
        return self.sesion.execute(consulta).scalar_one_or_none()

    # Partidas ------------------------------------------------------------------------------------

    def ultima_vez(self, servidor_id: UUID, juego: str) -> dict[str, datetime]:
        """Por cada caso del juego que jugó la persona, la última vez."""
        consulta = (
            select(JuegoRespuesta.item_id, func.max(JuegoRespuesta.creada))
            .where(JuegoRespuesta.servidor_id == servidor_id, JuegoRespuesta.juego == juego)
            .group_by(JuegoRespuesta.item_id)
        )
        return dict(self.sesion.execute(consulta).all())

    def guardar_partida(
        self,
        servidor_id: UUID,
        item_id: str,
        juego: str,
        momento: str | None,
        respuesta: dict[str, Any],
        aciertos: int,
        total: int,
        creada: datetime,
    ) -> None:
        self.sesion.execute(
            insert(JUEGOS_RESPUESTAS).values(
                servidor_id=servidor_id, item_id=item_id, juego=juego, momento=momento, respuesta=respuesta,
                aciertos=aciertos, total=total, creada=creada,
            )
        )

    # Lección de Pregunta del Manual -------------------------------------------------------------

    def respuestas_de_leccion(self, servidor_id: UUID, pregunta_ids: list[str], desde: datetime) -> list[RespuestaLeccion]:
        """La primera respuesta guardada desde `desde` a cada una de esas preguntas (las que no tienen, no salen)."""
        consulta = (
            select(RespuestaPregunta.pregunta_id, Pregunta.habilidad_id, RespuestaPregunta.correcta)
            .join(Pregunta, Pregunta.id == RespuestaPregunta.pregunta_id)
            .where(
                RespuestaPregunta.servidor_id == servidor_id,
                RespuestaPregunta.pregunta_id.in_(pregunta_ids),
                RespuestaPregunta.creada >= desde,
            )
            .order_by(RespuestaPregunta.creada)
        )
        primeras: dict[str, RespuestaLeccion] = {}
        for pregunta_id, habilidad_id, correcta in self.sesion.execute(consulta).all():
            primeras.setdefault(pregunta_id, RespuestaLeccion(pregunta_id, habilidad_id, bool(correcta)))
        return [primeras[p] for p in pregunta_ids if p in primeras]


def repositorio_juegos(sesion: Session = Depends(obtener_sesion)) -> RepositorioJuegos:
    """Dependencia de FastAPI. En pruebas se reemplaza con dependency_overrides."""
    return RepositorioJuegos(sesion)

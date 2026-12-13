"""Lo que el chat lee y escribe en la base: solo la tabla `uso_ia` (sin migración). El texto de las conversaciones
no se guarda."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agentes.costo import Uso
from app.agentes.repositorio_juegos_ia import RepositorioJuegosIA
from app.chat.servicio import AGENTE, JUEGO
from app.db.modelos import UsoIa
from app.db.sesion import obtener_sesion


class RepositorioChat:
    def __init__(self, sesion: Session):
        self.sesion = sesion
        self._ia = RepositorioJuegosIA(sesion)

    def gasto_desde(self, desde: datetime) -> float:
        """Lo que gastaron todos los juegos con IA desde `desde`: el tope diario es uno solo."""
        return self._ia.gasto_desde(desde)

    def mensajes_desde(self, perfil_id: UUID, desde: datetime) -> int:
        consulta = select(func.count()).select_from(UsoIa).where(
            UsoIa.perfil_id == perfil_id, UsoIa.juego == JUEGO, UsoIa.agente == AGENTE, UsoIa.creado >= desde
        )
        return int(self.sesion.execute(consulta).scalar_one())

    def registrar_usos(self, perfil_id: UUID, usos: list[Uso], creado: datetime) -> None:
        self._ia.registrar_usos(perfil_id, JUEGO, usos, creado)

    def confirmar(self) -> None:
        self.sesion.commit()


def repositorio_chat(sesion: Session = Depends(obtener_sesion)) -> RepositorioChat:
    return RepositorioChat(sesion)

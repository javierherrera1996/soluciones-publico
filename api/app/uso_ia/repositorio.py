"""Lo que el medidor de uso lee de la base: la tabla `uso_ia`, sumada por tarea. Solo agregados: ni `perfil_id` ni
texto salen de aquí. En las pruebas se reemplaza con `app.dependency_overrides` por uno en memoria."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from fastapi import Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.modelos import UsoIa
from app.db.sesion import obtener_sesion


@dataclass(frozen=True)
class UsoPorTarea:
    tarea: str
    llamadas: int
    gasto_usd: float


class RepositorioUsoIA:
    def __init__(self, sesion: Session):
        self.sesion = sesion

    def por_tarea_desde(self, desde: datetime) -> list[UsoPorTarea]:
        """Llamadas y gasto de cada tarea (`uso_ia.juego`) desde `desde`."""
        consulta = (
            select(UsoIa.juego, func.count(), func.coalesce(func.sum(UsoIa.costo_usd), 0))
            .where(UsoIa.creado >= desde)
            .group_by(UsoIa.juego)
        )
        return [UsoPorTarea(str(j), int(n), float(g)) for j, n, g in self.sesion.execute(consulta).all()]


def repositorio_uso_ia(sesion: Session = Depends(obtener_sesion)) -> RepositorioUsoIA:
    return RepositorioUsoIA(sesion)

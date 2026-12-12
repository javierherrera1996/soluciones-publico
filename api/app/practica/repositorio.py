"""Acceso a la base de la práctica: consultas pequeñas sobre la `Session` de la solicitud.

Las rutas lo reciben con `Depends(repositorio_practica)`; en las pruebas se reemplaza con
`app.dependency_overrides` por uno en memoria con los mismos métodos. Nada aquí confirma la
transacción salvo `confirmar()`: la ruta decide cuándo.
"""

from dataclasses import dataclass
from datetime import date
from typing import Any, Literal
from uuid import UUID

from fastapi import Depends
from sqlalchemy import func, insert, select, update
from sqlalchemy.dialects.postgresql import insert as insert_pg
from sqlalchemy.orm import Session

from app.db.modelos import Caso, Juego, Perfil, Respuesta, Rubrica, Servidor
from app.db.sesion import obtener_sesion

RUBRICA_PRINCIPAL = "principal"
# Las escrituras van con las tablas (Core), no con los modelos del ORM: no hay objetos que sincronizar.
SERVIDORES, JUEGO, PERFILES, RESPUESTAS = (m.__table__ for m in (Servidor, Juego, Perfil, Respuesta))
EstadoRespuesta = Literal["no_existe", "pendiente", "evaluada"]


@dataclass(frozen=True)
class FilaJuego:
    racha: int
    ultima_practica: date | None
    xp_total: int
    xp_semana: int


def consulta_caso_siguiente(servidor_id: UUID | None):
    """Orden fijo del sprint 1: primero los casos sin responder, por `orden`; si ya respondió todos,
    el que respondió hace más tiempo (según su respuesta más reciente a ese caso)."""
    ultima = (
        select(Respuesta.caso_id, func.max(Respuesta.creado).label("ultima"))
        .where(Respuesta.servidor_id == servidor_id)
        .group_by(Respuesta.caso_id)
        .subquery()
    )
    return (
        select(Caso.id, Caso.titulo, Caso.habilidades, Caso.enunciado, Caso.canal, Caso.perfil, Caso.dificultad_b)
        .outerjoin(ultima, ultima.c.caso_id == Caso.id)
        .order_by(ultima.c.ultima.asc().nulls_first(), Caso.orden.asc(), Caso.id.asc())
        .limit(1)
    )


class RepositorioPractica:
    def __init__(self, sesion: Session):
        self.sesion = sesion

    def servidor_de(self, perfil_id: UUID, bloquear: bool = False) -> UUID | None:
        """El servidor de un perfil (solo el rol usuario tiene). Con `bloquear`, bloquea la fila del perfil."""
        consulta = select(Perfil.servidor_id).where(Perfil.id == perfil_id)
        if bloquear:
            consulta = consulta.with_for_update()
        return self.sesion.execute(consulta).scalar_one_or_none()

    def crear_servidor(self, perfil_id: UUID, alias: str) -> UUID:
        """Para un usuario sin servidor (por ejemplo, un admin que pasó a usuario): crea su servidor y su
        juego y los enlaza al perfil, como hace el disparador `crear_perfil`."""
        nuevo = insert(SERVIDORES).values(alias=alias).returning(SERVIDORES.c.id)
        servidor_id = self.sesion.execute(nuevo).scalar_one()
        self.sesion.execute(insert_pg(JUEGO).values(servidor_id=servidor_id).on_conflict_do_nothing())
        self.sesion.execute(update(PERFILES).where(PERFILES.c.id == perfil_id).values(servidor_id=servidor_id))
        return servidor_id

    def juego_de(self, servidor_id: UUID, bloquear: bool = False) -> FilaJuego | None:
        consulta = select(Juego.racha, Juego.ultima_practica, Juego.xp_total, Juego.xp_semana).where(
            Juego.servidor_id == servidor_id
        )
        if bloquear:
            consulta = consulta.with_for_update()
        fila = self.sesion.execute(consulta).first()
        return FilaJuego(*fila) if fila else None

    def guardar_racha(self, servidor_id: UUID, racha: int, ultima_practica: date) -> None:
        """Escribe la racha; si el servidor no tiene fila en `juego`, la crea."""
        sentencia = insert_pg(JUEGO).values(servidor_id=servidor_id, racha=racha, ultima_practica=ultima_practica)
        sentencia = sentencia.on_conflict_do_update(
            index_elements=[JUEGO.c.servidor_id],
            set_={"racha": sentencia.excluded.racha, "ultima_practica": sentencia.excluded.ultima_practica},
        )
        self.sesion.execute(sentencia)

    def caso_siguiente(self, servidor_id: UUID | None) -> dict[str, Any] | None:
        fila = self.sesion.execute(consulta_caso_siguiente(servidor_id)).mappings().first()
        return dict(fila) if fila else None

    def respuesta_modelo(self, caso_id: str) -> str | None:
        return self.sesion.execute(select(Caso.respuesta_modelo).where(Caso.id == caso_id)).scalar_one_or_none()

    def rubrica(self) -> list[dict[str, Any]] | None:
        """Los criterios de la rúbrica 'principal', o None si todavía no se cargó."""
        consulta = select(Rubrica.criterios).where(Rubrica.id == RUBRICA_PRINCIPAL)
        return self.sesion.execute(consulta).scalar_one_or_none()

    def crear_respuesta(self, servidor_id: UUID, caso_id: str, texto: str) -> UUID:
        sentencia = insert(RESPUESTAS).values(servidor_id=servidor_id, caso_id=caso_id, texto=texto)
        return self.sesion.execute(sentencia.returning(RESPUESTAS.c.id)).scalar_one()

    def estado_respuesta(self, respuesta_id: UUID, servidor_id: UUID) -> EstadoRespuesta:
        """Si la respuesta es de ese servidor y si ya tiene autoevaluación. Bloquea la fila hasta confirmar."""
        consulta = (
            select(Respuesta.autoevaluacion)
            .where(Respuesta.id == respuesta_id, Respuesta.servidor_id == servidor_id)
            .with_for_update()
        )
        fila = self.sesion.execute(consulta).first()
        if fila is None:
            return "no_existe"
        return "pendiente" if fila.autoevaluacion is None else "evaluada"

    def guardar_autoevaluacion(self, respuesta_id: UUID, valores: dict[str, float]) -> None:
        sentencia = update(RESPUESTAS).where(RESPUESTAS.c.id == respuesta_id).values(autoevaluacion=valores)
        self.sesion.execute(sentencia)

    def confirmar(self) -> None:
        self.sesion.commit()


def repositorio_practica(sesion: Session = Depends(obtener_sesion)) -> RepositorioPractica:
    """Dependencia de FastAPI. En pruebas se reemplaza con dependency_overrides."""
    return RepositorioPractica(sesion)

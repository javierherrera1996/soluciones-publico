"""Acceso a la base del motor: preguntas aprobadas, respuestas del usuario, `dominio` y `eventos`.

Las rutas lo reciben con `Depends(repositorio_motor)`; en las pruebas se reemplaza por uno en memoria con los
mismos métodos. Comparte la sesión de la solicitud con el repositorio de la práctica, así que todo queda en una
sola transacción. Nada aquí confirma salvo `confirmar()`: la ruta decide cuándo.

Orden de los bloqueos, para no trabarse entre solicitudes: la pregunta, el perfil y después `dominio`.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import Depends
from sqlalchemy import func, insert, select, update
from sqlalchemy.dialects.postgresql import insert as insert_pg
from sqlalchemy.orm import Session

from app.db.modelos import Caso, Dominio, Evento, Habilidad, Pregunta, Respuesta, RespuestaPregunta
from app.db.sesion import obtener_sesion
from app.motor.bkt import DECIMALES
from app.motor.selector import Candidata, EstadoHabilidad, FilaHistorial
from app.practica.repositorio import RepositorioPractica

# Las escrituras van con las tablas (Core), no con los modelos del ORM, como en la práctica.
PREGUNTAS, RESPUESTAS_PREGUNTAS, DOMINIO, EVENTOS = (
    m.__table__ for m in (Pregunta, RespuestaPregunta, Dominio, Evento)
)
APROBADA = "aprobada"


@dataclass(frozen=True)
class FilaPregunta:
    """Una pregunta aprobada, con la respuesta: solo sale al usuario después de responder."""

    id: str
    tipo: str
    enunciado: str
    opciones: list[str]
    correcta: int
    explicacion: str
    fuentes: list[dict[str, Any]]
    habilidad_id: str | None
    curso: str | None
    imagen: dict[str, Any] | None  # formato `imagen` (migración 0006): url, alt y crédito
    dificultad_b: float


COLUMNAS_PREGUNTA = (
    Pregunta.id,
    Pregunta.tipo,
    Pregunta.enunciado,
    Pregunta.opciones,
    Pregunta.correcta,
    Pregunta.explicacion,
    Pregunta.fuentes,
    Pregunta.habilidad_id,
    Pregunta.curso,
    Pregunta.imagen,
    Pregunta.dificultad_b,
)
COLUMNAS_ESTADO = (Dominio.p_dominio, Dominio.theta, Dominio.intentos, Dominio.dominada_en)


def _estado(p_dominio: float, theta: float, intentos: int, dominada_en: datetime | None) -> EstadoHabilidad:
    """La columna es `real`: P(L) vuelve a 4 decimales para que el nivel se calcule igual al guardar y al leer."""
    return EstadoHabilidad(round(float(p_dominio), DECIMALES), float(theta), intentos, dominada_en)


class RepositorioMotor:
    def __init__(self, sesion: Session):
        self.sesion = sesion
        self._practica = RepositorioPractica(sesion)

    # Servidor de la persona (el mismo de la práctica) ------------------------------------------

    def servidor_de(self, perfil_id: UUID, bloquear: bool = False) -> UUID | None:
        return self._practica.servidor_de(perfil_id, bloquear)

    def crear_servidor(self, perfil_id: UUID, alias: str) -> UUID:
        return self._practica.crear_servidor(perfil_id, alias)

    # Preguntas -----------------------------------------------------------------------------------

    def candidatas(self) -> list[Candidata]:
        """Las preguntas aprobadas, con su habilidad y su dificultad: lo que necesita el selector."""
        consulta = select(Pregunta.id, Pregunta.habilidad_id, Pregunta.dificultad_b).where(
            Pregunta.estado == APROBADA
        )
        return [Candidata(id_, habilidad_id, float(b)) for id_, habilidad_id, b in self.sesion.execute(consulta).all()]

    def pregunta(self, pregunta_id: str, bloquear: bool = False) -> FilaPregunta | None:
        """Una pregunta aprobada, o None si no existe o no está aprobada. Con `bloquear`, bloquea su fila."""
        consulta = select(*COLUMNAS_PREGUNTA).where(Pregunta.id == pregunta_id, Pregunta.estado == APROBADA)
        if bloquear:
            consulta = consulta.with_for_update()
        fila = self.sesion.execute(consulta).first()
        return FilaPregunta(*fila[:-1], float(fila[-1])) if fila else None

    def guardar_dificultad(self, pregunta_id: str, dificultad_b: float) -> None:
        """El Elo de la pregunta. No toca `actualizada`, que es la fecha de la última edición de un admin."""
        self.sesion.execute(update(PREGUNTAS).where(PREGUNTAS.c.id == pregunta_id).values(dificultad_b=dificultad_b))

    def historial(self, servidor_id: UUID) -> list[FilaHistorial]:
        """Por cada pregunta que respondió la persona: su habilidad y la primera y la última vez."""
        consulta = (
            select(
                RespuestaPregunta.pregunta_id,
                Pregunta.habilidad_id,
                func.min(RespuestaPregunta.creada),
                func.max(RespuestaPregunta.creada),
            )
            .join(Pregunta, Pregunta.id == RespuestaPregunta.pregunta_id)
            .where(RespuestaPregunta.servidor_id == servidor_id)
            .group_by(RespuestaPregunta.pregunta_id, Pregunta.habilidad_id)
        )
        return [FilaHistorial(*fila) for fila in self.sesion.execute(consulta).all()]

    def crear_respuesta(
        self, servidor_id: UUID, pregunta_id: str, elegida: int, correcta: bool, creada: datetime
    ) -> UUID:
        sentencia = insert(RESPUESTAS_PREGUNTAS).values(
            servidor_id=servidor_id, pregunta_id=pregunta_id, elegida=elegida, correcta=correcta, creada=creada
        )
        return self.sesion.execute(sentencia.returning(RESPUESTAS_PREGUNTAS.c.id)).scalar_one()

    # Habilidades y dominio -----------------------------------------------------------------------

    def habilidades(self) -> list[tuple[str, str]]:
        """(id, nombre) de todas las habilidades, por id."""
        consulta = select(Habilidad.id, Habilidad.nombre).order_by(Habilidad.id)
        return [(id_, nombre) for id_, nombre in self.sesion.execute(consulta).all()]

    def dimensiones(self) -> dict[str, str]:
        """La dimensión de cada habilidad (`habilidades.dimension`, migración 0007), por id."""
        consulta = select(Habilidad.id, Habilidad.dimension).order_by(Habilidad.id)
        return {id_: dimension for id_, dimension in self.sesion.execute(consulta).all()}

    def criterios(self, habilidad_ids: list[str]) -> dict[str, list[str]]:
        """Los criterios de la rúbrica que cuentan para cada habilidad (`habilidades.criterios`)."""
        consulta = select(Habilidad.id, Habilidad.criterios).where(Habilidad.id.in_(habilidad_ids))
        return {id_: list(criterios) for id_, criterios in self.sesion.execute(consulta).all()}

    def habilidades_de_respuesta(self, respuesta_id: UUID) -> list[str]:
        """Las habilidades del caso de una respuesta de la práctica."""
        consulta = (
            select(Caso.habilidades).join(Respuesta, Respuesta.caso_id == Caso.id).where(Respuesta.id == respuesta_id)
        )
        return list(self.sesion.execute(consulta).scalar_one_or_none() or [])

    def estados(self, servidor_id: UUID) -> dict[str, EstadoHabilidad]:
        """Las filas de `dominio` de la persona, por habilidad. Las que no tiene no aparecen."""
        consulta = select(Dominio.habilidad_id, *COLUMNAS_ESTADO).where(Dominio.servidor_id == servidor_id)
        return {fila[0]: _estado(*fila[1:]) for fila in self.sesion.execute(consulta).all()}

    def estado_para_actualizar(self, servidor_id: UUID, habilidad_id: str) -> EstadoHabilidad:
        """La fila de `dominio`, bloqueada hasta confirmar. Si no existe, la crea con P(L0) = 0,30 y theta = 0."""
        nueva = insert_pg(DOMINIO).values(servidor_id=servidor_id, habilidad_id=habilidad_id).on_conflict_do_nothing()
        self.sesion.execute(nueva)
        consulta = (
            select(*COLUMNAS_ESTADO)
            .where(Dominio.servidor_id == servidor_id, Dominio.habilidad_id == habilidad_id)
            .with_for_update()
        )
        return _estado(*self.sesion.execute(consulta).one())

    def guardar_estado(self, servidor_id: UUID, habilidad_id: str, estado: EstadoHabilidad, ahora: datetime) -> None:
        sentencia = (
            update(DOMINIO)
            .where(DOMINIO.c.servidor_id == servidor_id, DOMINIO.c.habilidad_id == habilidad_id)
            .values(
                p_dominio=estado.p_dominio,
                theta=estado.theta,
                intentos=estado.intentos,
                dominada_en=estado.dominada_en,
                actualizado=ahora,
            )
        )
        self.sesion.execute(sentencia)

    # Eventos -------------------------------------------------------------------------------------

    def registrar_evento(self, perfil_id: UUID, tipo: str, datos: dict[str, Any], creado: datetime) -> None:
        """Una fila de `eventos` para los indicadores oficiales (uso activo mensual, recordación a 3 meses)."""
        self.sesion.execute(insert(EVENTOS).values(perfil_id=perfil_id, tipo=tipo, datos=datos, creado=creado))

    def confirmar(self) -> None:
        self.sesion.commit()


def repositorio_motor(sesion: Session = Depends(obtener_sesion)) -> RepositorioMotor:
    """Dependencia de FastAPI. En pruebas se reemplaza con dependency_overrides."""
    return RepositorioMotor(sesion)

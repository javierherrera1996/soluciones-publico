"""Modelos Pydantic de los juegos con IA. Cada uno sigue su schema en `contratos/schemas/` (conversacion_* y
traducelo_*)."""

from __future__ import annotations

from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

Momento = Literal["calentamiento", "reto", "bonus"]
Canal = Literal["ventanilla", "telefono", "digital"]
NivelAnimo = Literal["furioso", "molesto", "inquieto", "tranquilo", "contento"]
Autor = Literal["ciudadano", "servidor"]


class Animo(BaseModel):
    valor: int = Field(ge=0, le=100)
    nivel: NivelAnimo


class TurnoSalida(BaseModel):
    n: int
    autor: Autor
    texto: str
    animo: Animo | None = None


class CasoConversacion(BaseModel):
    id: str
    titulo: str
    canal: Canal
    habilidades: list[str]


class ConversacionInicio(BaseModel):
    """conversacion_inicio.schema.json"""

    id: UUID
    caso: CasoConversacion
    momento: Momento | None
    turnos: list[TurnoSalida]
    animo: Animo
    max_turnos: int
    turnos_restantes: int
    estado: Literal["abierta", "calificada"]


class NuevoTurno(BaseModel):
    """conversacion_nuevo_turno.schema.json"""

    model_config = ConfigDict(extra="forbid")

    texto: str = Field(min_length=1, max_length=1000)


class ConversacionRespuesta(BaseModel):
    """conversacion_respuesta.schema.json: el turno de la persona y la respuesta del ciudadano."""

    turno_servidor: TurnoSalida
    turno_ciudadano: TurnoSalida
    animo: Animo
    fin: bool
    turnos_restantes: int


class CriterioCalificado(BaseModel):
    id: str
    nombre: str
    puntaje: float = Field(ge=0, le=1)
    lecturas: list[float]
    incierto: bool
    evidencia: str
    retroalimentacion: str
    cita: dict[str, Any] | None


class CambioHabilidad(BaseModel):
    id: str
    antes: float
    despues: float


class Calificacion(BaseModel):
    criterios: list[CriterioCalificado]
    comentario: str
    intento_manipulacion: bool
    aciertos: int
    total: int
    habilidades: list[CambioHabilidad]


class ConversacionResultado(Calificacion):
    """conversacion_resultado.schema.json"""

    conversacion_id: UUID
    momento: Momento | None
    animo: Animo


class FraseTraducelo(BaseModel):
    """traducelo_frase.schema.json: lo que ve la persona antes de escribir (sin la versión clara)."""

    id: str
    titulo: str
    contexto: str
    frase_funcionario: str
    tiempo_s: int
    habilidades: list[str]
    momento: Momento | None


class RespuestaTraducelo(BaseModel):
    """traducelo_respuesta.schema.json"""

    model_config = ConfigDict(extra="forbid")

    texto: str = Field(min_length=1, max_length=1000)
    segundos: float | None = Field(None, ge=0, le=3600)
    momento: Momento | None = None


class TraduceloResultado(Calificacion):
    """traducelo_resultado.schema.json"""

    frase_id: str
    momento: Momento | None
    fuera_de_tiempo: bool
    version_clara: str
    datos_obligatorios: list[str]
    problemas: list[str]
    fuentes: list[dict[str, Any]]

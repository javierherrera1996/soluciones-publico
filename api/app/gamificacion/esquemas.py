"""Entradas y salidas de las rutas del hábito. Cada modelo sigue su schema en `contratos/schemas/`
(`gamificacion_estado`, `gamificacion_pausa`, `liga_semanal`, `liga_preferencia`, `gamificacion_encuesta` y
`gamificacion_encuesta_respuesta`)."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.gamificacion.liga import Division, Resultado, Zona
from app.gamificacion.reglas import Momento


class NivelSalida(BaseModel):
    numero: int = Field(ge=1)
    xp_desde: int = Field(ge=0)
    xp_hasta: int = Field(ge=1)


class RachaSalida(BaseModel):
    dias: int = Field(ge=0)
    practico_hoy: bool
    record: int = Field(ge=0)


class MomentoMeta(BaseModel):
    momento: Momento
    hecho: bool


class MetaSalida(BaseModel):
    momentos: list[MomentoMeta]
    hechos: int = Field(ge=0, le=3)
    total: int = Field(ge=1)
    cumplida: bool


class ResumenLiga(BaseModel):
    participa: bool
    division: Division | None
    posicion: int | None = Field(default=None, ge=1)
    jugadores: int | None = Field(default=None, ge=1)


class GamificacionEstado(BaseModel):
    """`gamificacion_estado.schema.json`: GET /v1/gamificacion y POST /v1/pausa."""

    xp_total: int = Field(ge=0)
    xp_semana: int = Field(ge=0)
    xp_hoy: int = Field(ge=0)
    nivel: NivelSalida
    racha: RachaSalida
    meta_diaria: MetaSalida
    liga: ResumenLiga


class PausaCompletada(BaseModel):
    """`gamificacion_pausa.schema.json`: POST /v1/pausa."""

    model_config = ConfigDict(extra="forbid")

    momento: Momento | None = None
    segundos: int = Field(ge=10, le=600)


class JugadorLiga(BaseModel):
    posicion: int = Field(ge=1)
    alias: str
    xp_semana: int = Field(ge=0)
    soy_yo: bool
    sintetico: bool
    zona: Zona


class Cupos(BaseModel):
    suben: int = Field(ge=0)
    bajan: int = Field(ge=0)


class SemanaAnterior(BaseModel):
    semana: date
    division: Division
    posicion: int | None = Field(default=None, ge=1)
    resultado: Resultado


class LigaSalida(BaseModel):
    """`liga_semanal.schema.json`: GET /v1/liga."""

    semana: date
    cierra: datetime
    participa: bool
    division: Division | None
    grupo: int | None = Field(default=None, ge=0)
    cupos: Cupos
    jugadores: list[JugadorLiga]
    anterior: SemanaAnterior | None
    hay_sinteticos: bool


class PreferenciaLiga(BaseModel):
    """`liga_preferencia.schema.json`: PATCH /v1/liga/preferencia (entrada y salida)."""

    model_config = ConfigDict(extra="forbid")

    en_liga: bool = Field(strict=True)


TipoEvento = Literal["juego_completado", "respuesta_pregunta", "fichas_confianza"]


class ItemEncuesta(BaseModel):
    id: Literal["preparado", "valorado", "satisfecho"]
    texto: str


class EncuestaSalida(BaseModel):
    """GET /v1/gamificacion/encuesta: si toca mostrar la encuesta de satisfacción laboral."""

    pendiente: bool
    motivo: Literal["primera", "seguimiento"] | None
    items: list[ItemEncuesta]
    minimo: int = 1
    maximo: int = 5
    ultima: date | None
    proxima: date | None


Valor = int | None


class EncuestaRespuesta(BaseModel):
    """POST /v1/gamificacion/encuesta. Cada ítem de 1 a 5 o null (saltado); `omitida` es «ahora no»."""

    model_config = ConfigDict(extra="forbid")

    preparado: Valor = Field(default=None, ge=1, le=5, strict=True)
    valorado: Valor = Field(default=None, ge=1, le=5, strict=True)
    satisfecho: Valor = Field(default=None, ge=1, le=5, strict=True)
    omitida: bool = Field(default=False, strict=True)

    @model_validator(mode="after")
    def _coherente(self) -> "EncuestaRespuesta":
        valores = (self.preparado, self.valorado, self.satisfecho)
        if self.omitida and any(v is not None for v in valores):
            raise ValueError("si la encuesta se deja para después, no lleva respuestas")
        if not self.omitida and all(v is None for v in valores):
            raise ValueError("responde al menos un ítem o deja la encuesta para después")
        return self

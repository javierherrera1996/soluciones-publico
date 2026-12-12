"""Entradas y salidas de las rutas de práctica. Cada modelo sigue su schema en `contratos/schemas/`."""

from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.esquemas import Perfil

Canal = Literal["ventanilla", "telefono", "digital"]
Habilidad = Literal["empatia", "lenguaje_claro", "manejo_conflicto", "gestion_peticiones"]
CriterioId = Literal["empatia", "claridad", "solucion", "plazo"]
Liga = Literal["bronce", "plata", "oro", "diamante"]

META_DIARIA = 100  # sprint 1: fija
LIGA_INICIAL: Liga = "bronce"  # sprint 1: todos en bronce; la liga es del sprint 2


class Caso(BaseModel):
    """`caso.schema.json`: el caso sin `respuesta_modelo`. `perfil` se omite si el caso no lo tiene."""

    id: str
    titulo: str
    habilidades: list[Habilidad]
    enunciado: str
    canal: Canal
    perfil: dict[str, Any] | None = None
    dificultad_b: float


class NuevaRespuesta(BaseModel):
    """`nueva_respuesta.schema.json`."""

    model_config = ConfigDict(extra="forbid")

    caso_id: str
    texto: str = Field(min_length=1, max_length=2000)


class CriterioRubrica(BaseModel):
    id: CriterioId
    nombre: str = Field(min_length=1)
    anclas: dict[Literal["0", "0.5", "1"], Annotated[str, Field(min_length=1)]] = Field(min_length=3, max_length=3)


class Rubrica(BaseModel):
    """`rubrica.schema.json`: cuatro criterios con anclas de 0, 0,5 y 1."""

    criterios: list[CriterioRubrica] = Field(min_length=4, max_length=4)


class RespuestaCreada(BaseModel):
    """`respuesta_creada.schema.json`: la respuesta modelo y la rúbrica para autoevaluarse."""

    respuesta_id: UUID
    respuesta_modelo: str
    rubrica: Rubrica


def _puntaje(valor: float) -> float:
    if valor not in (0, 0.5, 1):
        raise ValueError("debe ser 0, 0.5 o 1")
    return valor


# Estricto: acepta 0, 0.5 y 1 (también 1.0), pero no true ni "1".
Puntaje = Annotated[float, Field(strict=True), AfterValidator(_puntaje)]


class Autoevaluacion(BaseModel):
    """`autoevaluacion.schema.json`: 0, 0,5 o 1 por criterio."""

    model_config = ConfigDict(extra="forbid")

    empatia: Puntaje
    claridad: Puntaje
    solucion: Puntaje
    plazo: Puntaje

    def para_guardar(self) -> dict[str, int | float]:
        """Como en el SPEC: {"empatia": 1, "claridad": 0.5, ...} (enteros cuando no hay mitad)."""
        return {k: (v if v == 0.5 else int(v)) for k, v in self.model_dump().items()}


class EstadoJuego(BaseModel):
    """`estado_juego.schema.json`."""

    racha: int = Field(ge=0)
    xp_total: int = Field(ge=0)
    xp_semana: int = Field(ge=0)
    meta_diaria: int = Field(ge=1)
    xp_hoy: int = Field(ge=0)
    liga: Liga


class Yo(BaseModel):
    """`yo.schema.json`: `juego` es null para un admin."""

    perfil: Perfil
    juego: EstadoJuego | None

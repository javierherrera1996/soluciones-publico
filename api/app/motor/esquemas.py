"""Entradas y salidas de las rutas del usuario con preguntas y dominio. Cada modelo sigue su schema en
`contratos/schemas/` (`pregunta`, `respuesta_pregunta`, `resultado_pregunta`, `fuente`, `dominio` y
`dominio_dimensiones`)."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.motor.bkt import Nivel

TipoPregunta = Literal["opcion_multiple", "verdadero_falso"]


class Imagen(BaseModel):
    """`imagen.schema.json`: escena opcional del enunciado. Sale tal como está guardada."""

    model_config = ConfigDict(extra="ignore")

    url: str
    alt: str
    credito: str | None = None


class Pregunta(BaseModel):
    """`pregunta.schema.json`: lo que ve el usuario, sin la correcta, la explicación ni las fuentes.
    `imagen` solo sale cuando la pregunta tiene una (la ruta responde con exclude_unset)."""

    id: str
    tipo: TipoPregunta
    enunciado: str
    opciones: list[str]
    habilidad: str | None
    curso: str | None
    imagen: Imagen | None = None


class RespuestaPregunta(BaseModel):
    """`respuesta_pregunta.schema.json`: el índice de la opción elegida, desde 0. Estricto: ni "1" ni true."""

    model_config = ConfigDict(extra="forbid")

    elegida: int = Field(strict=True, ge=0, le=4)


class Fuente(BaseModel):
    """`fuente.schema.json`. Se devuelve tal como está guardada: los campos que no trae no se agregan."""

    model_config = ConfigDict(extra="ignore")

    tipo: Literal["manual", "documento", "otra"]
    referencia: str
    texto: str | None = None
    capitulo: str | None = None
    pagina: int | None = None
    pagina_pdf: int | None = None
    entrada: str | None = None
    cita: int | None = None
    documento_id: str | None = None
    url: str | None = None
    nota: str | None = None
    detalle: dict[str, Any] | None = None


class ResultadoPregunta(BaseModel):
    """`resultado_pregunta.schema.json`: si acertó, cuál era la correcta, por qué y con qué fuentes."""

    correcta: bool
    indice_correcto: int
    explicacion: str
    fuentes: list[Fuente]


class HabilidadDominio(BaseModel):
    id: str
    nombre: str
    p_dominio: float = Field(ge=0, le=1)
    nivel: Nivel


class Dominio(BaseModel):
    """`dominio.schema.json`: todas las habilidades; las que no ha practicado salen con P(L0) = 0,30."""

    habilidades: list[HabilidadDominio]


Dimension = Literal["tecnica", "socioemocional", "estrategica"]


class HabilidadDeDimension(BaseModel):
    id: str
    nombre: str
    p_dominio: float = Field(ge=0, le=1)
    nivel: Nivel
    intentos: int = Field(ge=0)


class DimensionDominio(BaseModel):
    id: Dimension
    nombre: str
    avance: float = Field(ge=0, le=1, description="Promedio de P(L) de sus habilidades; sin intentos, P(L0).")
    nivel: Nivel
    habilidades: list[HabilidadDeDimension]


class DominioDimensiones(BaseModel):
    """`dominio_dimensiones.schema.json` (GET /v1/yo/dominio): las tres dimensiones, en orden, con sus habilidades.
    `mas_debil` es la de menor avance (en un empate, la primera del orden)."""

    dimensiones: list[DimensionDominio]
    mas_debil: Dimension

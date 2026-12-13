"""Modelos de /v1/admin/documentos y de las preguntas que propone la IA (HAC-27).

Cada uno sigue su schema en `contratos/schemas/` (`nuevo_documento`, `documento`, `lista_documentos`,
`nueva_pregunta` y `fuente`). La API corre en Vercel con raíz `api/` y no lee `contratos/`, así que las reglas
se repiten aquí; `tests/test_creador_preguntas.py` revisa que lo que pasa estos modelos también cumpla el
JSON Schema del contrato.
"""

from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

EstadoDocumento = Literal["procesando", "listo", "error"]
TipoPregunta = Literal["opcion_multiple", "verdadero_falso"]
Grupo = Literal["tecnica", "socioemocional", "estrategica"]
GRUPOS: tuple[Grupo, ...] = ("tecnica", "socioemocional", "estrategica")
VERDADERO_FALSO = ("Verdadero", "Falso")

MAX_TITULO = 200
MAX_TEXTO = 200_000


def _sin_nulos(texto: str) -> str:
    # Postgres no guarda el carácter NUL en una columna text; en un texto pegado no significa nada.
    return texto.replace("\x00", "")


class NuevoDocumento(BaseModel):
    """POST /v1/admin/documentos (nuevo_documento.schema.json). Título y texto sin espacios en los bordes."""

    model_config = ConfigDict(extra="forbid")

    titulo: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_TITULO)]
    texto: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_TEXTO)]

    @field_validator("titulo", "texto", mode="before")
    @classmethod
    def _quitar_nulos(cls, valor: object) -> object:
        return _sin_nulos(valor) if isinstance(valor, str) else valor


class Documento(BaseModel):
    """Un documento sin su texto (documento.schema.json)."""

    id: UUID
    titulo: str
    estado: EstadoDocumento
    creado: datetime
    preguntas_generadas: int = Field(ge=0)
    error: str | None

    @field_validator("creado")
    @classmethod
    def _con_zona(cls, valor: datetime) -> datetime:
        # Postgres (timestamptz) ya trae la zona; una fecha sin zona se toma en UTC para que sea RFC 3339.
        return valor if valor.tzinfo else valor.replace(tzinfo=timezone.utc)


class ListaDocumentos(BaseModel):
    """GET /v1/admin/documentos (lista_documentos.schema.json): el más reciente primero."""

    documentos: list[Documento]


Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class FuenteDocumento(BaseModel):
    """Una `fuente` de tipo documento (fuente.schema.json): la cita literal y el documento de donde sale."""

    model_config = ConfigDict(extra="forbid")

    tipo: Literal["documento"] = "documento"
    referencia: Annotated[Texto, StringConstraints(max_length=500)]
    texto: Annotated[Texto, StringConstraints(max_length=2000)]
    documento_id: UUID


class NuevaPreguntaIA(BaseModel):
    """Una pregunta que propone la IA, en el formato `nueva_pregunta`, con las reglas que el schema revisa con
    if/then: verdadero_falso lleva «Verdadero» y «Falso»; opcion_multiple, 4 o 5 opciones; la correcta cae dentro
    de las opciones. Además, las opciones no se repiten. Siempre nace en borrador (D22), sin curso y sin imagen."""

    model_config = ConfigDict(extra="forbid")

    tipo: TipoPregunta
    enunciado: Annotated[Texto, StringConstraints(max_length=1000)]
    opciones: list[Annotated[Texto, StringConstraints(max_length=300)]] = Field(min_length=2, max_length=5)
    correcta: int = Field(ge=0, le=4)
    explicacion: Annotated[Texto, StringConstraints(max_length=2000)]
    fuentes: list[FuenteDocumento] = Field(min_length=1, max_length=10)
    grupo: Grupo
    habilidad: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$")] | None
    curso: None = None
    imagen: None = None  # el creador no hace imágenes: queda en null y una persona puede agregarla al revisar
    dificultad_b: float = Field(default=0.0, ge=-3, le=3)
    estado: Literal["borrador"] = "borrador"

    @model_validator(mode="after")
    def _opciones_y_correcta(self) -> "NuevaPreguntaIA":
        if self.tipo == "verdadero_falso" and tuple(self.opciones) != VERDADERO_FALSO:
            raise ValueError("verdadero_falso lleva las opciones «Verdadero» y «Falso», en ese orden")
        if self.tipo == "opcion_multiple" and len(self.opciones) < 4:
            raise ValueError("opcion_multiple lleva 4 o 5 opciones")
        if self.correcta >= len(self.opciones):
            raise ValueError("la opción correcta no está entre las opciones")
        if len({o.casefold() for o in self.opciones}) != len(self.opciones):
            raise ValueError("hay opciones repetidas")
        return self

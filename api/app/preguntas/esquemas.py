"""Modelos del banco de preguntas para el admin (SPEC §5.1 y §7). Cada uno sigue su schema en `contratos/schemas/`:
`fuente`, `imagen`, `pregunta_admin`, `lista_preguntas_admin`, `nueva_pregunta` y `cambio_pregunta`.

Las reglas que el schema escribe con if/then (cuántas opciones lleva cada tipo y que la correcta caiga dentro)
están en `revisar_opciones`. Las revisa la ruta, no el modelo: así el PATCH las mira con la pregunta ya combinada
y el error dice qué pasa (el manejador de 422 de `app/errores.py` solo nombra el campo).
"""

from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator

TipoPregunta = Literal["opcion_multiple", "verdadero_falso"]
EstadoPregunta = Literal["borrador", "aprobada", "descartada"]
OrigenPregunta = Literal["semilla", "manual", "ia"]
Grupo = Literal["tecnica", "socioemocional", "estrategica"]

PATRON_ID = r"^[a-z0-9]+(-[a-z0-9]+)*$"
PATRON_HABILIDAD = r"^[a-z][a-z0-9_]*$"

Opcion = Annotated[str, Field(min_length=1, max_length=300)]
Enunciado = Annotated[str, Field(min_length=1, max_length=1000)]
Explicacion = Annotated[str, Field(min_length=1, max_length=2000)]
Habilidad = Annotated[str | None, Field(pattern=PATRON_HABILIDAD)]
Curso = Annotated[str | None, Field(pattern=PATRON_ID, max_length=80)]
Dificultad = Annotated[float, Field(ge=-3, le=3, strict=True)]
# Cuántas opciones lleva cada tipo (opcion_multiple: 4, 5 como máximo; verdadero_falso: «Verdadero» y «Falso»).
OPCIONES_POR_TIPO: dict[str, tuple[int, int]] = {"opcion_multiple": (4, 5), "verdadero_falso": (2, 2)}


def revisar_opciones(tipo: str, opciones: list[str], correcta: int) -> str | None:
    """None si `opciones` y `correcta` cumplen las reglas de `tipo`; si no, el mensaje para quien escribe."""
    minimo, maximo = OPCIONES_POR_TIPO[tipo]
    if not minimo <= len(opciones) <= maximo:
        if tipo == "verdadero_falso":
            return "Una pregunta de verdadero o falso lleva dos opciones: «Verdadero» y «Falso»."
        return "Una pregunta de opción múltiple lleva 4 o 5 opciones."
    if not 0 <= correcta < len(opciones):
        return "La respuesta correcta tiene que ser una de las opciones."
    return None


class Fuente(BaseModel):
    """fuente.schema.json: la cita que respalda una pregunta. En `manual` y `documento` el texto es obligatorio,
    y `documento` lleva `documento_id`. Al guardarla se quitan los campos en null (`como_json`)."""

    model_config = ConfigDict(extra="forbid")

    tipo: Literal["manual", "documento", "otra"]
    referencia: str = Field(min_length=1, max_length=500)
    texto: str | None = Field(None, min_length=1, max_length=2000)
    capitulo: str | None = Field(None, min_length=1, max_length=20)
    pagina: StrictInt | None = Field(None, ge=1)
    pagina_pdf: StrictInt | None = Field(None, ge=1)
    entrada: str | None = Field(None, min_length=1, max_length=80)
    cita: StrictInt | None = Field(None, ge=0)
    documento_id: UUID | None = None
    url: str | None = Field(None, max_length=2000, pattern=r"^https://\S+$")
    nota: str | None = Field(None, min_length=1, max_length=1000)
    detalle: dict[str, Any] | None = None

    @model_validator(mode="after")
    def _texto_y_documento(self) -> "Fuente":
        if self.tipo in ("manual", "documento") and self.texto is None:
            raise ValueError("Una fuente del Manual o de un documento lleva la cita exacta en «texto».")
        if self.tipo == "documento" and self.documento_id is None:
            raise ValueError("Una fuente de tipo documento lleva su documento_id.")
        return self

    def como_json(self) -> dict[str, Any]:
        return self.model_dump(mode="json", exclude_none=True)


Fuentes = Annotated[list[Fuente], Field(min_length=1, max_length=10)]


class Imagen(BaseModel):
    """imagen.schema.json: escena opcional que acompaña el enunciado. Siempre con texto alternativo."""

    model_config = ConfigDict(extra="forbid")

    url: str = Field(min_length=2, max_length=2000, pattern=r"^(https://|/preguntas/)")
    alt: str = Field(min_length=1, max_length=400)
    credito: str | None = Field(None, min_length=1, max_length=200)

    def como_json(self) -> dict[str, Any]:
        return self.model_dump(mode="json", exclude_none=True)


class NuevaPregunta(BaseModel):
    """POST /v1/admin/preguntas (nueva_pregunta.schema.json). La API pone el id, origen = manual, creada_por,
    las fechas y `cita_verificada`. Sin `estado`, nace aprobada. La habilidad es obligatoria y el grupo sale de
    ella (si llega uno, se reemplaza)."""

    model_config = ConfigDict(extra="forbid")

    tipo: TipoPregunta
    enunciado: Enunciado
    opciones: list[Opcion] = Field(min_length=2, max_length=5)
    correcta: StrictInt = Field(ge=0, le=4)
    explicacion: Explicacion
    fuentes: Fuentes
    habilidad: Annotated[str, Field(pattern=PATRON_HABILIDAD)]
    grupo: Grupo | None = None  # lo deriva la API de la habilidad
    curso: Curso = None
    imagen: Imagen | None = None
    dificultad_b: Dificultad = 0.0
    estado: Literal["borrador", "aprobada"] = "aprobada"


class CambioPregunta(BaseModel):
    """PATCH /v1/admin/preguntas/{id} (cambio_pregunta.schema.json): al menos un campo. Aprobar es
    {"estado": "aprobada"}. Un campo en null (habilidad, curso, imagen) se borra; uno que no llega queda igual."""

    model_config = ConfigDict(extra="forbid")

    tipo: TipoPregunta | None = None
    enunciado: Enunciado | None = None
    opciones: list[Opcion] | None = Field(None, min_length=2, max_length=5)
    correcta: StrictInt | None = Field(None, ge=0, le=4)
    explicacion: Explicacion | None = None
    fuentes: Fuentes | None = None
    grupo: Grupo | None = None
    habilidad: Habilidad = None
    curso: Curso = None
    imagen: Imagen | None = None
    dificultad_b: Dificultad | None = None
    estado: EstadoPregunta | None = None

    @model_validator(mode="after")
    def _algo_llega(self) -> "CambioPregunta":
        if not self.model_fields_set:
            raise ValueError("Manda al menos un campo para cambiar.")
        # Solo habilidad, curso e imagen aceptan null: los demás, si llegan, traen un valor.
        for campo in self.model_fields_set - {"habilidad", "curso", "imagen"}:
            if getattr(self, campo) is None:
                raise ValueError(f"El campo {campo} no puede ir vacío.")
        return self


class PreguntaAdmin(BaseModel):
    """pregunta_admin.schema.json: la pregunta completa, con la correcta, las fuentes y la revisión."""

    id: str
    tipo: TipoPregunta
    enunciado: str
    opciones: list[str]
    habilidad: str | None
    curso: str | None
    # Tal como está guardada (formato `imagen`), o null.
    imagen: dict[str, Any] | None = None
    correcta: int
    explicacion: str
    # Tal como están guardadas: se validaron contra `fuente` al entrar (API o script de siembra).
    fuentes: list[dict[str, Any]]
    estado: EstadoPregunta
    origen: OrigenPregunta
    grupo: Grupo
    documento_id: UUID | None
    cita_verificada: bool
    creada: datetime
    actualizada: datetime
    dificultad_b: float

    @field_validator("creada", "actualizada")
    @classmethod
    def _con_zona(cls, valor: datetime) -> datetime:
        """El contrato pide fecha con zona (date-time). Si la base la devuelve sin zona, es UTC."""
        return valor if valor.tzinfo else valor.replace(tzinfo=UTC)


class ConteoPreguntas(BaseModel):
    todas: int
    borrador: int
    aprobada: int
    descartada: int


class ListaPreguntasAdmin(BaseModel):
    """GET /v1/admin/preguntas (lista_preguntas_admin.schema.json). `conteo` no aplica los filtros."""

    preguntas: list[PreguntaAdmin]
    conteo: ConteoPreguntas

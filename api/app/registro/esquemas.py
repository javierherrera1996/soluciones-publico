"""Modelos de /v1/yo/registro. Siguen `contratos/schemas/registro.schema.json` y `registro_entrada.schema.json`."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.agentes.datos_personales import buscar_dato_personal

Canal = Literal["presencial", "telefonico", "virtual", "escrito"]

NOMBRE_MIN, NOMBRE_MAX = 2, 80


class TextoAutorizacion(BaseModel):
    version: str
    responsable: str
    resumen: str
    completo: str


class Registro(BaseModel):
    """GET /v1/yo/registro: lo que la persona declaró, si autoriza hoy y el texto vigente."""

    nombre: str | None
    correo: str
    entidad: str | None
    canal: Canal | None
    autoriza: bool
    version_texto: str | None  # la versión que aceptó o retiró por última vez; null si nunca respondió
    autorizado_en: datetime | None  # fecha de la última fila de autorizaciones_datos
    registro_completo: bool
    texto: TextoAutorizacion
    entidades: list[str]


class RegistroEntrada(BaseModel):
    """PUT /v1/yo/registro."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    nombre: str = Field(min_length=NOMBRE_MIN, max_length=NOMBRE_MAX)
    entidad: str | None = Field(default=None, max_length=120)
    canal: Canal | None = None
    autoriza: bool
    version_texto: str | None = None  # si autoriza, la versión del texto que vio; debe ser la vigente

    @field_validator("nombre")
    @classmethod
    def nombre_sin_datos_personales(cls, valor: str) -> str:
        valor = " ".join(valor.split())
        if any(c.isdigit() for c in valor) or buscar_dato_personal(valor):
            raise ValueError("El nombre no puede llevar correos ni números de documento.")
        return valor

    @field_validator("entidad")
    @classmethod
    def entidad_vacia_es_null(cls, valor: str | None) -> str | None:
        return valor or None

"""Modelos del chat de escenarios. Siguen `contratos/schemas/chat_entrada.schema.json` y `chat_respuesta.schema.json`."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MAX_MENSAJES = 10
MAX_TEXTO = 1_000


class MensajeChat(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rol: Literal["usuario", "asistente"]
    texto: str = Field(min_length=1, max_length=MAX_TEXTO)


class EntradaChat(BaseModel):
    """chat_entrada.schema.json: la conversación hasta ahora; el último mensaje es la pregunta nueva."""

    model_config = ConfigDict(extra="forbid")

    mensajes: list[MensajeChat] = Field(min_length=1, max_length=MAX_MENSAJES)


class CitaChat(BaseModel):
    entrada: str
    capitulo: str
    pagina: int
    texto: str


class RespuestaChat(BaseModel):
    """chat_respuesta.schema.json"""

    texto: str
    citas: list[CitaChat]

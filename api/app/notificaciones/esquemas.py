"""Entradas y salidas de /v1/notificaciones/*. Cada modelo sigue su schema en `contratos/schemas/`."""

from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

TipoNotificacion = Literal["recordatorio", "racha_en_riesgo", "repaso", "preguntas_nuevas", "rol_cambiado", "sistema"]

# Estrictos, como el JSON Schema: `true` y `7`, no "true" ni "7".
Booleano = Annotated[bool, Field(strict=True)]
Hora = Annotated[int, Field(strict=True, ge=0, le=23)]
Base64Url = r"^[A-Za-z0-9_-]+={0,2}$"


class Notificacion(BaseModel):
    """`notificacion.schema.json`. `leida` es `leida_en is not null` en la tabla."""

    id: UUID
    tipo: TipoNotificacion
    titulo: str = Field(min_length=1, max_length=120)
    cuerpo: str = Field(min_length=1, max_length=500)
    # Solo rutas internas: empieza con / y no con // ni /\ (igual que el check de la tabla).
    url: str | None = Field(max_length=300, pattern=r"^/([^/\\]|$)")
    creada: datetime
    leida: bool


class ListaNotificaciones(BaseModel):
    """`lista_notificaciones.schema.json`: las más recientes primero y el total sin leer (globo de la campana)."""

    notificaciones: list[Notificacion]
    sin_leer: int = Field(ge=0)


class PreferenciasNotificacion(BaseModel):
    """`preferencias_notificacion.schema.json`. Los tres campos son obligatorios; la hora puede ser null."""

    model_config = ConfigDict(extra="forbid")

    recordatorio_activo: Booleano
    hora_recordatorio: Hora | None
    push_activo: Booleano


PREFERENCIAS_POR_DEFECTO = PreferenciasNotificacion(recordatorio_activo=True, hora_recordatorio=None, push_activo=False)


class LlavesPush(BaseModel):
    model_config = ConfigDict(extra="forbid")

    p256dh: str = Field(min_length=1, max_length=200, pattern=Base64Url)
    auth: str = Field(min_length=1, max_length=100, pattern=Base64Url)


class SuscripcionPush(BaseModel):
    """`suscripcion_push.schema.json`: lo que devuelve `PushSubscription.toJSON()` en el navegador."""

    model_config = ConfigDict(extra="forbid")

    endpoint: str = Field(max_length=2000, pattern=r"^https://[^\s]+$")
    expirationTime: float | None = None  # noqa: N815 (nombre del navegador); la API no lo usa
    keys: LlavesPush


class ClavePush(BaseModel):
    """`clave_push.schema.json`: la llave pública VAPID en base64url, para `applicationServerKey`."""

    clave_publica: str = Field(min_length=1, pattern=r"^[A-Za-z0-9_-]+$")


class ResultadoDespacho(BaseModel):
    """Salida de POST /v1/interno/notificaciones/despachar. Sin contrato: solo la lee el cron."""

    fecha: date  # el día en Bogotá
    hora: int  # la hora en Bogotá, 0 a 23
    ocupado: bool  # otro despacho estaba corriendo: este no hizo nada
    recordatorios: int
    rachas_en_riesgo: int
    push_disponible: bool  # sin llaves VAPID, los avisos quedan solo en la app
    push_enviados: int
    push_fallidos: int
    push_bloqueados: int  # suscripciones guardadas con un servicio push fuera de la lista: no se envía y se borran
    suscripciones_borradas: int  # el servicio push respondió 404 o 410

"""Una llamada a Claude con salida estructurada, para el ciudadano simulado y el evaluador (SPEC §9).

- Salida estructurada con `output_config.format` (JSON Schema reducido). Sin `temperature`, `top_p`, `top_k` ni
  `tool_choice` forzado.
- Revisa `stop_reason` antes de leer: `refusal` no se reintenta; `max_tokens` o un JSON que no pasa la
  validación de quien llama se reintentan una vez.
- Si la IA no responde a tiempo, está ocupada o se cae la conexión, se reintenta una vez después de 1 s.
- Devuelve el uso de cada intento que llegó a responder, para registrarlo en `uso_ia` aunque al final falle.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from typing import Any

import anthropic

from app.agentes.costo import Uso, uso_de

log = logging.getLogger(__name__)

# Respaldo del servidor para Sonnet: si declina por política, Anthropic reintenta con su modelo de respaldo.
# Haiku 5.5 no tiene respaldo del servidor: se llama sin esta beta.
BETA_RESPALDO = "server-side-fallback-2026-07-01"

MENSAJE_TIEMPO = "La IA no respondió a tiempo. Intenta de nuevo."
MENSAJE_OCUPADA = "La IA está muy ocupada en este momento. Espera un minuto e intenta de nuevo."
MENSAJE_CONEXION = "No pudimos conectarnos con la IA. Intenta de nuevo en un momento."
MENSAJE_LLAVE = "La práctica con IA no está disponible ahora. Puedes seguir con los otros juegos."
MENSAJE_SOLICITUD = "La IA no aceptó la solicitud. Intenta de nuevo; si se repite, avísale al equipo técnico."
MENSAJE_RECHAZO = "La IA no quiso responder a ese mensaje. Escríbelo de otra forma, pensando en la persona que atiendes."
MENSAJE_ILEGIBLE = "La IA devolvió algo que no pudimos leer. Intenta de nuevo."


class ErrorIA(Exception):
    """La IA no dio una salida usable. `codigo` es uno de app/errores.py; `usos`, lo que sí se gastó."""

    def __init__(self, codigo: str, mensaje: str, usos: list[Uso] | None = None, reintentar: bool = False):
        super().__init__(mensaje)
        self.codigo, self.mensaje, self.usos, self.reintentar = codigo, mensaje, list(usos or []), reintentar


def _crear(cliente: Any, *, modelo: str, max_tokens: int, sistema: str, mensaje: str, esquema: dict[str, Any],
           esfuerzo: str, respaldo: bool) -> Any:
    argumentos: dict[str, Any] = {
        "model": modelo,
        "max_tokens": max_tokens,
        "system": sistema,
        "messages": [{"role": "user", "content": mensaje}],
        "output_config": {"effort": esfuerzo, "format": {"type": "json_schema", "schema": esquema}},
    }
    if respaldo:
        argumentos |= {"betas": [BETA_RESPALDO], "fallbacks": "default"}
    try:
        return cliente.beta.messages.create(**argumentos)
    except anthropic.APITimeoutError as e:  # va antes: es una APIConnectionError
        raise ErrorIA("LLM_NO_DISPONIBLE", MENSAJE_TIEMPO, reintentar=True) from e
    except anthropic.APIConnectionError as e:
        raise ErrorIA("LLM_NO_DISPONIBLE", MENSAJE_CONEXION, reintentar=True) from e
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as e:
        log.error("ia: la llave de Anthropic no funciona (HTTP %s)", e.status_code)
        raise ErrorIA("NO_DISPONIBLE", MENSAJE_LLAVE) from e
    except anthropic.RateLimitError as e:
        raise ErrorIA("LLM_NO_DISPONIBLE", MENSAJE_OCUPADA, reintentar=True) from e
    except anthropic.APIStatusError as e:
        log.error("ia: la API respondió HTTP %s", e.status_code)
        if e.status_code >= 500:
            raise ErrorIA("LLM_NO_DISPONIBLE", MENSAJE_OCUPADA, reintentar=True) from e
        raise ErrorIA("LLM_NO_DISPONIBLE", MENSAJE_SOLICITUD) from e


def _json_de(respuesta: Any) -> dict[str, Any]:
    """El objeto JSON de la respuesta, después de revisar por qué paró el modelo."""
    motivo = getattr(respuesta, "stop_reason", None)
    if motivo == "refusal":
        detalle = getattr(respuesta, "stop_details", None)
        log.warning("ia: el modelo declinó (categoría %s)", getattr(detalle, "category", None))
        raise ErrorIA("SALIDA_INVALIDA", MENSAJE_RECHAZO)
    if motivo == "max_tokens":
        raise ErrorIA("SALIDA_INVALIDA", MENSAJE_ILEGIBLE, reintentar=True)
    bloques = getattr(respuesta, "content", None) or []
    texto = next((b.text for b in bloques if getattr(b, "type", None) == "text"), None)
    try:
        datos = json.loads(texto) if texto else None
    except json.JSONDecodeError:
        datos = None
    if not isinstance(datos, dict):
        raise ErrorIA("SALIDA_INVALIDA", MENSAJE_ILEGIBLE, reintentar=True)
    return datos


def llamar_json(
    cliente: Any,
    *,
    agente: str,
    modelo: str,
    sistema: str,
    mensaje: str,
    esquema: dict[str, Any],
    esfuerzo: str,
    max_tokens: int,
    respaldo: bool,
    validar: Callable[[dict[str, Any]], Any],
) -> tuple[Any, list[Uso]]:
    """Hasta dos intentos. `validar` recibe el JSON y devuelve lo que se usa; si lanza ValueError, la salida no
    sirve y se reintenta. Devuelve (lo validado, usos). Lanza ErrorIA si los dos intentos fallan."""
    usos: list[Uso] = []
    for intento in range(2):
        try:
            respuesta = _crear(cliente, modelo=modelo, max_tokens=max_tokens, sistema=sistema, mensaje=mensaje,
                               esquema=esquema, esfuerzo=esfuerzo, respaldo=respaldo)
            usos.append(uso_de(respuesta, agente, modelo))
            datos = _json_de(respuesta)
            try:
                return validar(datos), usos
            except (ValueError, TypeError, KeyError) as e:
                log.warning("ia: %s devolvió una salida que no sirve (%s)", agente, e)
                raise ErrorIA("SALIDA_INVALIDA", MENSAJE_ILEGIBLE, reintentar=True) from e
        except ErrorIA as e:
            e.usos = usos
            if not e.reintentar or intento == 1:
                raise
            if e.codigo == "LLM_NO_DISPONIBLE":
                time.sleep(1.0)
    raise AssertionError("inalcanzable")  # pragma: no cover

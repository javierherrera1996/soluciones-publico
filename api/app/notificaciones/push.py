"""Envío de notificaciones push con VAPID (pywebpush).

Sin `VAPID_CLAVE_PUBLICA`, `VAPID_CLAVE_PRIVADA` y `VAPID_CORREO` no hay push: `GET /v1/notificaciones/clave`
responde NO_DISPONIBLE y el despacho deja los avisos solo en la app (SPEC §3). La llave privada nunca sale
de la API ni va a los logs; tampoco los `endpoint`, que son direcciones secretas de cada navegador.
"""

import base64
import binascii
import json
import logging
import re
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Literal, Protocol
from uuid import UUID

from app.config import Config, config

log = logging.getLogger(__name__)

TTL_S = 6 * 60 * 60  # un aviso que no llegó en 6 horas ya no sirve (el de la racha vence a medianoche)
ESPERA_S = 10  # por envío; sin esto, requests espera para siempre
HILOS = 8  # envíos a la vez: el cron corre en una función de Vercel con tiempo limitado
LARGO_LLAVE_PUBLICA = 65  # punto P-256 sin comprimir: 0x04 + X + Y

ResultadoEnvio = Literal["enviado", "vencida", "fallido"]

# Servicios push de los navegadores (Chrome y Edge viejo, Firefox, Edge en Windows, Safari). El `endpoint` lo manda
# el navegador y el despacho le hace POST desde nuestra red: solo se acepta uno de estos, para no pegarle a otra
# máquina (SSRF). Un host es de la lista si es uno de HOSTS_PUSH o un subdominio de uno de SUFIJOS_PUSH.
HOSTS_PUSH = frozenset({"fcm.googleapis.com", "updates.push.services.mozilla.com", "web.push.apple.com"})
SUFIJOS_PUSH = ("googleapis.com", "push.services.mozilla.com", "notify.windows.com")
_ETIQUETA = re.compile(r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?")


@dataclass(frozen=True)
class SuscripcionGuardada:
    perfil_id: UUID
    endpoint: str
    p256dh: str
    auth: str


class EnviadorPush(Protocol):
    def enviar(self, suscripcion: SuscripcionGuardada, datos: dict[str, Any]) -> ResultadoEnvio: ...


def endpoint_permitido(endpoint: str) -> bool:
    """True si el `endpoint` es `https://<host de la lista>/...`, sin puerto, usuario ni IP.

    El host tiene que ser solo letras, números, puntos y guiones (así no hay `@`, `:`, `\\`, `%` ni corchetes
    que otro analizador de URL pudiera leer distinto) y terminar exactamente en un servicio de la lista:
    `fcm.googleapis.com.evil.test` no pasa."""
    if not endpoint.startswith("https://"):
        return False
    autoridad = re.split(r"[/?#]", endpoint[len("https://"):], maxsplit=1)[0]
    if not autoridad.isascii():  # `.lower()` convertiría p. ej. el signo de Kelvin en una «k»
        return False
    autoridad = autoridad.lower()
    etiquetas = autoridad.split(".")
    if not all(_ETIQUETA.fullmatch(e) for e in etiquetas):  # vacío, puerto, usuario, IPv6, `..`, punto final
        return False
    if autoridad in HOSTS_PUSH:
        return True
    return any(autoridad.endswith("." + sufijo) for sufijo in SUFIJOS_PUSH)


def _sin_relleno(valor: str) -> str:
    return valor.strip().rstrip("=")


def clave_publica(cfg: Config) -> str | None:
    """La llave pública VAPID en base64url sin relleno, o None si el push no está configurado.

    Pide las tres variables: con la pública sola el navegador se suscribiría, pero nada se podría enviar."""
    if not (cfg.vapid_clave_publica.strip() and cfg.vapid_clave_privada.strip() and cfg.vapid_correo.strip()):
        return None
    clave = _sin_relleno(cfg.vapid_clave_publica)
    crudo = b""
    if re.fullmatch(r"[A-Za-z0-9_-]+", clave):
        try:
            crudo = base64.urlsafe_b64decode(clave + "=" * (-len(clave) % 4))
        except (binascii.Error, ValueError):
            pass
    if len(crudo) != LARGO_LLAVE_PUBLICA or crudo[0] != 4:
        log.error("VAPID_CLAVE_PUBLICA no es una llave P-256 en base64url: el push queda apagado.")
        return None
    return clave


def contacto(correo: str) -> str:
    """El `sub` de VAPID: `mailto:` o `https:`. Si llega solo el correo, se le pone `mailto:`."""
    correo = correo.strip()
    return correo if correo.startswith(("mailto:", "https:")) else f"mailto:{correo}"


class EnviadorWebPush:
    """Cifra y envía con pywebpush. Se importa al crearlo para no cargar pywebpush en las demás rutas."""

    def __init__(self, clave_privada: str, sub: str, sesion_http: Any = None):
        from py_vapid import Vapid

        self._vapid = Vapid.from_string(private_key=_sin_relleno(clave_privada))
        self._sub = sub
        self._sesion_http = sesion_http  # en pruebas, una sesión falsa de requests

    def enviar(self, suscripcion: SuscripcionGuardada, datos: dict[str, Any]) -> ResultadoEnvio:
        from pywebpush import WebPushException, webpush

        if not endpoint_permitido(suscripcion.endpoint):  # el despacho ya las saca; esto es por si acaso
            return "fallido"
        try:
            webpush(
                subscription_info={"endpoint": suscripcion.endpoint,
                                   "keys": {"p256dh": suscripcion.p256dh, "auth": suscripcion.auth}},
                data=json.dumps(datos, ensure_ascii=False),
                vapid_private_key=self._vapid,
                # Un dict nuevo en cada envío: pywebpush le escribe `aud` (el servicio push de ese endpoint).
                vapid_claims={"sub": self._sub},
                ttl=TTL_S,
                timeout=ESPERA_S,
                requests_session=self._sesion_http,
            )
            return "enviado"
        except WebPushException as e:
            estado = getattr(e.response, "status_code", None)
            if estado in (404, 410):  # el navegador ya no tiene esa suscripción
                return "vencida"
            log.warning("El servicio push respondió %s.", estado)
            return "fallido"
        except Exception as e:  # red caída, llaves de la suscripción mal formadas, etc.
            log.warning("No se pudo enviar un push: %s.", type(e).__name__)
            return "fallido"


@lru_cache(maxsize=1)
def _enviador(clave_privada: str, sub: str) -> EnviadorPush | None:
    try:
        return EnviadorWebPush(clave_privada, sub)
    except Exception as e:
        log.error("VAPID_CLAVE_PRIVADA no es válida (%s): el push queda apagado.", type(e).__name__)
        return None


def enviador_push() -> EnviadorPush | None:
    """Dependencia de FastAPI: con qué se envían los push, o None si no hay llaves VAPID.
    En pruebas se reemplaza con dependency_overrides."""
    cfg = config()
    if clave_publica(cfg) is None:
        return None
    return _enviador(cfg.vapid_clave_privada, contacto(cfg.vapid_correo))


def enviar_todos(
    enviador: EnviadorPush, envios: Sequence[tuple[SuscripcionGuardada, dict[str, Any]]]
) -> list[ResultadoEnvio]:
    """Envía cada par (suscripción, datos), hasta `HILOS` a la vez. Devuelve los resultados en el mismo orden."""
    if not envios:
        return []
    with ThreadPoolExecutor(max_workers=min(HILOS, len(envios))) as hilos:
        return list(hilos.map(lambda par: enviador.enviar(*par), envios))

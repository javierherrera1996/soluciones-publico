"""Envío de correos por la API HTTP de Resend (`POST https://api.resend.com/emails`).

A Resend solo viajan el correo de la persona y su primer nombre (dentro del asunto y del cuerpo): nada más. Resend es
encargado del tratamiento, en Estados Unidos (SPEC «Correo de bienvenida»).

Nunca lanza: si Resend falla o tarda, solo queda un aviso en el log, sin el correo ni la llave. Sin `RESEND_API_KEY`
no se envía nada. Las pruebas reemplazan `enviador_correo` con un `Enviador` que lleva un transporte simulado.
"""

import logging
from dataclasses import dataclass

import httpx

from app.config import config
from app.correo.bienvenida import armar_bienvenida

URL_RESEND = "https://api.resend.com/emails"
TIEMPO_S = 5  # corto: es una tarea de fondo y el registro no depende de ella
# RFC 2606 y RFC 6761: nunca reciben correo. Ahí viven las cuentas demo y los datos de ejemplo (@ejemplo.test).
DOMINIOS_RESERVADOS = ("test", "example", "invalid", "localhost", "example.com", "example.net", "example.org")

registro = logging.getLogger(__name__)


def destino_valido(correo: str | None) -> bool:
    """Hay correo, tiene forma de correo y su dominio no es reservado."""
    correo = (correo or "").strip()
    if not correo or any(c.isspace() for c in correo) or correo.count("@") != 1:
        return False
    local, dominio = correo.split("@")
    dominio = dominio.lower().rstrip(".")
    if not local or "." not in dominio:  # sin dominio de verdad (p. ej. «ana@localhost»)
        return False
    return not any(dominio == d or dominio.endswith("." + d) for d in DOMINIOS_RESERVADOS)


@dataclass(frozen=True)
class Enviador:
    llave: str
    remitente: str
    app_url: str
    transporte: httpx.BaseTransport | None = None  # solo en pruebas

    def puede_enviar_a(self, correo: str | None) -> bool:
        return bool(self.llave) and destino_valido(correo)

    def enviar_bienvenida(self, correo: str, nombre: str | None) -> bool:
        """Envía el correo de bienvenida. Devuelve True si Resend lo aceptó. Nunca lanza."""
        if not self.puede_enviar_a(correo):
            return False
        mensaje = armar_bienvenida(nombre, self.app_url)
        try:
            with httpx.Client(timeout=TIEMPO_S, transport=self.transporte) as cliente:
                r = cliente.post(
                    URL_RESEND,
                    headers={"Authorization": f"Bearer {self.llave}"},
                    json={
                        "from": self.remitente,
                        "to": [correo.strip()],
                        "subject": mensaje.asunto,
                        "html": mensaje.html,
                        "text": mensaje.texto,
                    },
                )
        except Exception as e:  # noqa: BLE001 — el registro nunca falla por el correo
            registro.warning("No se pudo enviar el correo de bienvenida (%s).", type(e).__name__)
            return False
        if r.is_success:
            return True
        registro.warning("Resend rechazó el correo de bienvenida (HTTP %s).", r.status_code)
        return False


def enviador_correo() -> Enviador:
    """Dependencia: el enviador con la configuración del entorno. En pruebas se reemplaza."""
    cfg = config()
    return Enviador(llave=cfg.resend_api_key, remitente=cfg.correo_remitente, app_url=cfg.app_url)

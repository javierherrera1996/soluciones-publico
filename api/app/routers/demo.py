"""POST /v1/demo/sesion (HAC-10, SPEC §14): abre la sesión de una cuenta demo sin que la clave llegue al navegador.

La API pide a Supabase Auth un token con correo y DEMO_CLAVE (grant_type=password) y devuelve solo
`access_token` y `refresh_token`, que el front carga con `supabase.auth.setSession`. La clave no sale
en la respuesta ni en los registros, y el detalle de los errores de Supabase tampoco.
"""

import logging
from collections.abc import Iterator

import httpx
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field

from app.config import Config, config
from app.errores import ErrorApi
from app.esquemas import Rol

router = APIRouter(prefix="/v1/demo", tags=["demo"])
registro = logging.getLogger(__name__)

TIEMPO_S = 8  # Supabase Auth suele responder en menos de un segundo
DEMO_NO_DISPONIBLE = "La demo no está disponible en este momento."


class DemoEntrada(BaseModel):
    """demo_entrada.schema.json"""

    model_config = ConfigDict(extra="forbid")

    rol: Rol


class DemoSesion(BaseModel):
    """demo_sesion.schema.json"""

    access_token: str = Field(min_length=1)
    refresh_token: str = Field(min_length=1)


def cliente_http() -> Iterator[httpx.Client]:
    """Dependencia: cliente HTTP hacia Supabase. En pruebas se reemplaza con uno simulado (sin red)."""
    with httpx.Client(timeout=TIEMPO_S) as cliente:
        yield cliente


def _correo(cfg: Config, rol: Rol) -> str:
    return cfg.demo_admin_correo if rol == "admin" else cfg.demo_usuario_correo


def pedir_tokens(cliente: httpx.Client, cfg: Config, correo: str, rol: Rol) -> DemoSesion:
    """Inicia sesión en Supabase Auth con correo y clave. Cualquier falla sale como ErrorApi, sin detalles."""
    url = cfg.supabase_url.rstrip("/") + "/auth/v1/token"
    try:
        r = cliente.post(
            url,
            params={"grant_type": "password"},
            headers={"apikey": cfg.supabase_anon_key},
            json={"email": correo, "password": cfg.demo_clave},
        )
    except httpx.HTTPError as e:
        registro.warning("Supabase no respondió al abrir la demo %s (%s).", rol, type(e).__name__)
        raise ErrorApi("NO_DISPONIBLE", DEMO_NO_DISPONIBLE) from None
    if r.status_code == 429:
        registro.warning("Supabase limitó el ingreso de la demo %s (429).", rol)
        raise ErrorApi("LIMITE")
    if r.status_code != 200:
        registro.warning("Supabase rechazó el ingreso de la demo %s (HTTP %s).", rol, r.status_code)
        raise ErrorApi("NO_DISPONIBLE", DEMO_NO_DISPONIBLE)
    try:
        datos = r.json()
        return DemoSesion(access_token=datos["access_token"], refresh_token=datos["refresh_token"])
    except (ValueError, KeyError, TypeError):  # ValidationError de Pydantic es un ValueError
        registro.warning("Supabase devolvió una sesión sin tokens para la demo %s.", rol)
        raise ErrorApi("NO_DISPONIBLE", DEMO_NO_DISPONIBLE) from None


@router.post("/sesion", response_model=DemoSesion)
def abrir_sesion_demo(
    entrada: DemoEntrada,
    respuesta: Response,
    cfg: Config = Depends(config),
    cliente: httpx.Client = Depends(cliente_http),
) -> DemoSesion:
    correo = _correo(cfg, entrada.rol)
    if not (cfg.supabase_url and cfg.supabase_anon_key and correo and cfg.demo_clave):
        registro.warning("La demo %s no está configurada (faltan SUPABASE_* o DEMO_*).", entrada.rol)
        raise ErrorApi("NO_DISPONIBLE", DEMO_NO_DISPONIBLE)
    sesion = pedir_tokens(cliente, cfg, correo, entrada.rol)
    respuesta.headers["Cache-Control"] = "no-store"  # lleva tokens: que nadie la guarde
    return sesion

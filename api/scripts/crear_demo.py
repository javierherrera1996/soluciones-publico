"""Crea o actualiza las dos cuentas demo (SPEC §14) en Supabase Auth y las marca en la base.

Uso, desde api/ (lee las variables del entorno o de api/.env):

    .venv/bin/python scripts/crear_demo.py

Necesita SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, DEMO_USUARIO_CORREO, DEMO_ADMIN_CORREO, DEMO_CLAVE
y DATABASE_URL. La llave de servicio es solo para este script: nunca va a Vercel ni al front.

Por cada cuenta («Usuario demo» y «Admin demo»):
1. Si ya tiene perfil, cambia su clave y su `full_name` con PUT /auth/v1/admin/users/{id}.
   Si no, la crea con POST /auth/v1/admin/users (`email_confirm: true`) y el disparador
   `crear_perfil` le crea perfil, servidor y juego.
2. En `perfiles` deja `es_demo = true`, el nombre y el rol: `usuario` o `admin`. El admin demo
   conserva la fila de servidor y juego que le creó el disparador.

Se puede correr las veces que haga falta. Nunca imprime la clave ni las llaves.
"""

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

API = Path(__file__).resolve().parents[1]
if str(API) not in sys.path:
    sys.path.insert(0, str(API))

import httpx  # noqa: E402
from sqlalchemy import func, select, update  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.admin.datos import alias_de, crear_servidor  # noqa: E402
from app.config import Config, config  # noqa: E402
from app.db import modelos as m  # noqa: E402
from app.esquemas import Rol  # noqa: E402

TIEMPO_S = 15
VARIABLES = (
    "SUPABASE_URL",
    "SUPABASE_SERVICE_ROLE_KEY",
    "DEMO_USUARIO_CORREO",
    "DEMO_ADMIN_CORREO",
    "DEMO_CLAVE",
    "DATABASE_URL",
)


class ErrorDemo(Exception):
    """Falla que se explica en una línea, sin claves."""


@dataclass(frozen=True)
class CuentaDemo:
    correo: str
    nombre: str
    rol: Rol


def cuentas(cfg: Config) -> tuple[CuentaDemo, CuentaDemo]:
    return (
        CuentaDemo(cfg.demo_usuario_correo.strip(), "Usuario demo", "usuario"),
        CuentaDemo(cfg.demo_admin_correo.strip(), "Admin demo", "admin"),
    )


def faltantes(cfg: Config) -> list[str]:
    """Nombres de las variables que faltan (nunca sus valores)."""
    return [v for v in VARIABLES if not getattr(cfg, v.lower()).strip()]


# Supabase Auth (API de administración) ------------------------------------------------------


def _url(cfg: Config, ruta: str) -> str:
    return cfg.supabase_url.strip().rstrip("/") + ruta


def _encabezados(cfg: Config) -> dict[str, str]:
    llave = cfg.supabase_service_role_key.strip()
    return {"apikey": llave, "Authorization": f"Bearer {llave}"}


def _cuerpo(cfg: Config, cuenta: CuentaDemo) -> dict:
    return {"password": cfg.demo_clave, "email_confirm": True, "user_metadata": {"full_name": cuenta.nombre}}


def _falla(r: httpx.Response, accion: str) -> ErrorDemo:
    """Mensaje con el estado y el texto de Supabase (que no repite la clave)."""
    try:
        datos = r.json()
    except ValueError:
        datos = {}
    if not isinstance(datos, dict):
        datos = {}
    detalle = str(datos.get("msg") or datos.get("message") or datos.get("error_description") or "")
    mensaje = f"Supabase no pudo {accion} (HTTP {r.status_code})" + (f": {detalle}" if detalle else "") + "."
    if datos.get("error_code") == "email_exists" or "already" in detalle.lower():
        mensaje += (
            " La cuenta existe en Auth pero no tiene perfil: bórrala en Supabase → Authentication → Users"
            " y vuelve a correr el script."
        )
    return ErrorDemo(mensaje)


def crear_en_auth(cliente: httpx.Client, cfg: Config, cuenta: CuentaDemo) -> UUID:
    """POST /auth/v1/admin/users. Devuelve el id de la cuenta nueva."""
    cuerpo = {"email": cuenta.correo, **_cuerpo(cfg, cuenta)}
    r = cliente.post(_url(cfg, "/auth/v1/admin/users"), headers=_encabezados(cfg), json=cuerpo)
    if r.status_code not in (200, 201):
        raise _falla(r, f"crear {cuenta.correo}")
    try:
        return UUID(r.json()["id"])
    except (ValueError, KeyError, TypeError) as e:
        raise ErrorDemo(f"Supabase creó {cuenta.correo} pero no devolvió su id.") from e


def actualizar_en_auth(cliente: httpx.Client, cfg: Config, cuenta: CuentaDemo, id_: UUID) -> None:
    """PUT /auth/v1/admin/users/{id}: clave, nombre y correo confirmado."""
    r = cliente.put(_url(cfg, f"/auth/v1/admin/users/{id_}"), headers=_encabezados(cfg), json=_cuerpo(cfg, cuenta))
    if r.status_code != 200:
        raise _falla(r, f"actualizar {cuenta.correo}")


# Base de datos --------------------------------------------------------------------------------


def id_por_correo(sesion: Session, correo: str) -> UUID | None:
    consulta = select(m.Perfil.id).where(func.lower(m.Perfil.correo) == correo.lower())
    return sesion.execute(consulta).scalar_one_or_none()


def marcar_en_base(sesion: Session, id_: UUID, cuenta: CuentaDemo) -> None:
    """es_demo, nombre y rol. Si el usuario demo quedó sin servidor (era admin), le crea servidor y juego."""
    fila = sesion.execute(select(m.Perfil.servidor_id).where(m.Perfil.id == id_)).first()
    if fila is None:
        raise ErrorDemo(
            f"{cuenta.correo} existe en Auth pero no tiene perfil: revisa que el disparador crear_perfil"
            " esté creado (migración 0001) y vuelve a correr el script."
        )
    valores: dict = {"es_demo": True, "nombre": cuenta.nombre, "rol": cuenta.rol}
    if cuenta.rol == "usuario" and fila.servidor_id is None:
        valores["servidor_id"] = crear_servidor(sesion, alias_de(cuenta.nombre))
    sesion.execute(update(m.Perfil).where(m.Perfil.id == id_).values(**valores))


# Programa -------------------------------------------------------------------------------------


def ejecutar(cfg: Config, cliente: httpx.Client, sesion: Session) -> list[str]:
    """Crea o actualiza las dos cuentas; cada una queda guardada antes de seguir con la otra."""
    lineas = []
    for cuenta in cuentas(cfg):
        id_ = id_por_correo(sesion, cuenta.correo)
        if id_ is None:
            id_, estado = crear_en_auth(cliente, cfg, cuenta), "creada"
        else:
            actualizar_en_auth(cliente, cfg, cuenta, id_)
            estado = "actualizada"
        marcar_en_base(sesion, id_, cuenta)
        sesion.commit()
        lineas.append(f"{cuenta.nombre}: {cuenta.correo} {estado} (rol {cuenta.rol}, es_demo).")
    return lineas


def main(argv: list[str] | None = None, cfg: Config | None = None) -> int:
    argparse.ArgumentParser(description="Crea o actualiza las cuentas demo (SPEC §14).").parse_args(argv)
    cfg = cfg or config()
    faltan = faltantes(cfg)
    if faltan:
        print(f"Faltan variables: {', '.join(faltan)}. Ponlas en el entorno o en api/.env.", file=sys.stderr)
        return 2
    if cfg.demo_usuario_correo.strip().lower() == cfg.demo_admin_correo.strip().lower():
        print("DEMO_USUARIO_CORREO y DEMO_ADMIN_CORREO deben ser distintos.", file=sys.stderr)
        return 2

    from app.db.sesion import fabrica

    try:
        with httpx.Client(timeout=TIEMPO_S) as cliente, fabrica()() as sesion:
            for linea in ejecutar(cfg, cliente, sesion):
                print(linea)
    except ErrorDemo as e:
        print(f"No se terminó: {e}", file=sys.stderr)
        return 1
    except httpx.HTTPError as e:
        print(f"No se terminó: no hubo respuesta de Supabase ({type(e).__name__}).", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

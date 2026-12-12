"""Ingreso y roles (SPEC §10 y §14): verifica el token de Supabase y carga el perfil con su rol.

Uso en una ruta:

    @router.get("/v1/yo")
    def yo(perfil: Perfil = Depends(usuario_actual)): ...

    @router.get("/v1/admin/usuarios", dependencies=[Depends(requiere_rol("admin"))])

    @router.patch("/v1/admin/usuarios/{id}", dependencies=[Depends(requiere_rol("admin")), Depends(requiere_no_demo)])

El rol sale solo de la tabla `perfiles`, nunca del token ni de `user_metadata`.
"""

from collections.abc import Callable
from functools import lru_cache
from typing import Any
from uuid import UUID

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import config
from app.db.sesion import obtener_sesion
from app.errores import ErrorApi
from app.esquemas import Perfil, Rol

AUDIENCIA = "authenticated"
ALGORITMOS_JWKS = ("ES256", "RS256")  # llaves asimétricas publicadas en el JWKS del proyecto
ALGORITMO_SECRETO = "HS256"  # llave antigua; solo si hay SUPABASE_JWT_SECRET
HOLGURA_S = 30  # diferencia de reloj tolerada entre Supabase y la API

esquema_bearer = HTTPBearer(auto_error=False, bearerFormat="JWT", description="Token de acceso de Supabase.")


@lru_cache
def cliente_jwks() -> jwt.PyJWKClient:
    """Un cliente por proceso: guarda el JWKS 10 minutos y solo lo vuelve a pedir si llega un `kid` nuevo."""
    url = config().supabase_url.rstrip("/") + "/auth/v1/.well-known/jwks.json"
    return jwt.PyJWKClient(url, lifespan=600, timeout=5)


def _llave(token: str) -> tuple[Any, list[str]]:
    """Llave y algoritmo con que se verifica el token, según el `alg` del encabezado. Lanza PyJWTError si no hay."""
    alg = jwt.get_unverified_header(token).get("alg")
    if alg in ALGORITMOS_JWKS:
        jwk = cliente_jwks().get_signing_key_from_jwt(token)
        if jwk.algorithm_name not in ALGORITMOS_JWKS:
            raise jwt.InvalidKeyError("La llave del JWKS no es asimétrica.")
        # Se exige el algoritmo de la llave, no el que diga el token: evita confundir algoritmos.
        return jwk.key, [jwk.algorithm_name]
    secreto = config().supabase_jwt_secret
    if alg == ALGORITMO_SECRETO and secreto:
        return secreto, [ALGORITMO_SECRETO]
    raise jwt.InvalidAlgorithmError(f"Algoritmo no permitido: {alg!r}")


def verificar_token(token: str) -> dict[str, Any]:
    """Firma, audiencia y vencimiento (SPEC §14, paso 4). Devuelve los claims o lanza NO_AUTENTICADO."""
    try:
        llave, algoritmos = _llave(token)
        return jwt.decode(
            token,
            llave,
            algorithms=algoritmos,
            audience=AUDIENCIA,
            leeway=HOLGURA_S,
            options={"require": ["exp", "sub", "aud"]},
        )
    except jwt.PyJWTError as e:
        raise ErrorApi("NO_AUTENTICADO") from e


def sub_del_token(credenciales: HTTPAuthorizationCredentials | None = Depends(esquema_bearer)) -> UUID:
    """Dependencia: lee `Authorization: Bearer <token>`, lo verifica y devuelve el `sub` (id del perfil)."""
    if credenciales is None:
        raise ErrorApi("NO_AUTENTICADO")
    sub = verificar_token(credenciales.credentials)["sub"]
    try:
        return UUID(sub)
    except ValueError as e:
        raise ErrorApi("NO_AUTENTICADO") from e


CONSULTA_PERFIL = text(
    """
    select p.id, p.correo, p.nombre, p.rol, p.proveedor, p.es_demo, e.nombre as entidad
    from perfiles p
    left join servidores s on s.id = p.servidor_id
    left join entidades e on e.id = s.entidad_id
    where p.id = :id
    """
)

BuscadorPerfil = Callable[[UUID], Perfil | None]


def buscar_perfil(sesion: Session = Depends(obtener_sesion)) -> BuscadorPerfil:
    """Dependencia: devuelve la función que lee un perfil por id. En pruebas se reemplaza con dependency_overrides."""

    def buscar(id_: UUID) -> Perfil | None:
        fila = sesion.execute(CONSULTA_PERFIL, {"id": str(id_)}).mappings().first()
        return Perfil.model_validate(dict(fila)) if fila else None

    return buscar


def usuario_actual(
    sub: UUID = Depends(sub_del_token),
    buscar: BuscadorPerfil = Depends(buscar_perfil),
) -> Perfil:
    """Dependencia: el perfil de quien hace la solicitud. Sin token válido o sin perfil, NO_AUTENTICADO (401).

    Es síncrona a propósito: el JWKS y la base son llamadas bloqueantes y FastAPI las corre aparte.
    `sub_del_token` va primero, así que sin token válido no se abre la sesión de base."""
    perfil = buscar(sub)
    if perfil is None:
        raise ErrorApi("NO_AUTENTICADO", "Tu cuenta todavía no tiene perfil. Vuelve a entrar.")
    return perfil


def requiere_rol(*roles: Rol) -> Callable[..., Any]:
    """Dependencia: deja pasar solo a los roles dados; si no, SIN_PERMISO (403)."""

    async def dependencia(perfil: Perfil = Depends(usuario_actual)) -> Perfil:
        if perfil.rol not in roles:
            raise ErrorApi("SIN_PERMISO")
        return perfil

    return dependencia


async def requiere_no_demo(perfil: Perfil = Depends(usuario_actual)) -> Perfil:
    """Dependencia: bloquea las cuentas demo (por ejemplo, al cambiar un rol); si es demo, SIN_PERMISO (403)."""
    if perfil.es_demo:
        raise ErrorApi("SIN_PERMISO", "La cuenta demo solo puede mirar, no cambiar.")
    return perfil

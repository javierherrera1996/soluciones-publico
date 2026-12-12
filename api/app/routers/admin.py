"""Personas y roles para el admin (HAC-9, SPEC §5.1 y §14).

GET   /v1/admin/usuarios?rol=&q=   admin, también el demo          -> lista_usuarios
PATCH /v1/admin/usuarios/{id}      admin, no el demo, no el propio -> perfil
"""

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.admin import datos
from app.admin.esquemas import CambioRol, ListaUsuarios
from app.auth import requiere_no_demo, requiere_rol, usuario_actual
from app.db.sesion import obtener_sesion
from app.errores import ErrorApi
from app.esquemas import Perfil, Rol

router = APIRouter(prefix="/v1/admin", tags=["admin"])

solo_admin = requiere_rol("admin")


@router.get("/usuarios", response_model=ListaUsuarios)
def listar_usuarios(
    rol: Rol | None = None,
    q: str | None = Query(None, max_length=100, description="Busca en nombre y correo, sin distinguir mayúsculas."),
    quien: Perfil = Depends(solo_admin),
    sesion: Session = Depends(obtener_sesion),
) -> ListaUsuarios:
    # La cuenta demo de admin es pública: ve los correos de personas reales tapados y busca solo por nombre.
    usuarios = datos.listar_usuarios(sesion, rol, q, para_demo=quien.es_demo)
    return ListaUsuarios(usuarios=usuarios, conteo=datos.contar_por_rol(sesion))


@router.patch(
    "/usuarios/{id}",
    response_model=Perfil,
    dependencies=[Depends(solo_admin), Depends(requiere_no_demo)],
)
def cambiar_rol(
    id: UUID,
    cambio: CambioRol,
    quien: Perfil = Depends(usuario_actual),
    sesion: Session = Depends(obtener_sesion),
) -> Perfil:
    if id == quien.id:
        raise ErrorApi("SIN_PERMISO", "No puedes cambiar tu propio rol.")
    persona = datos.leer_persona_para_cambio(sesion, id)
    if persona is None:
        raise ErrorApi("NO_ENCONTRADO", "No encontramos a esa persona.")
    if cambio.rol == "usuario" and persona.servidor_id is None:
        # Un admin no tiene servidor; para practicar necesita uno, con su racha y XP en juego.
        datos.enlazar_servidor(sesion, id, datos.crear_servidor(sesion, datos.alias_de(persona.nombre)))
    datos.poner_rol(sesion, id, cambio.rol)
    usuario = datos.leer_usuario(sesion, id)  # misma transacción: el perfil sigue bloqueado y existe
    sesion.commit()
    if usuario is None:
        raise ErrorApi("NO_ENCONTRADO", "No encontramos a esa persona.")
    return usuario.perfil

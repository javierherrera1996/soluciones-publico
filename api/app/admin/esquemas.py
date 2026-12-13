"""Modelos de /v1/admin/*. Cada uno sigue su schema en `contratos/schemas/`."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from app.esquemas import Perfil, Rol


class UsuarioAdmin(BaseModel):
    """Una persona en la lista del admin (usuario_admin.schema.json). `racha` y `ultima_practica` son null
    para quien no tiene servidor."""

    perfil: Perfil
    racha: int | None = Field(ge=0)
    ultima_practica: date | None
    registro_completo: bool = False  # 0015: completó «Tu registro» con la autorización de datos


class Conteo(BaseModel):
    todos: int
    admin: int
    usuario: int


class ListaUsuarios(BaseModel):
    """GET /v1/admin/usuarios (lista_usuarios.schema.json). `conteo` no aplica los filtros."""

    usuarios: list[UsuarioAdmin]
    conteo: Conteo


class CambioRol(BaseModel):
    """PATCH /v1/admin/usuarios/{id} (cambio_rol.schema.json)."""

    model_config = ConfigDict(extra="forbid")

    rol: Rol

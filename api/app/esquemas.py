"""Modelos Pydantic de entrada y salida de la API. Cada uno sigue su schema en `contratos/schemas/`."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel

Rol = Literal["admin", "usuario"]
Proveedor = Literal["google", "azure", "email"]


class Perfil(BaseModel):
    """Quien entra (contratos/schemas/perfil.schema.json, SPEC §14). Todos los campos son obligatorios,
    aunque algunos puedan ser null."""

    id: UUID
    correo: str
    nombre: str | None
    rol: Rol
    proveedor: Proveedor | None
    es_demo: bool
    entidad: str | None

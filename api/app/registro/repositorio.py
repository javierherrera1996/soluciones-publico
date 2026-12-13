"""Acceso a datos del registro. Funciones pequeñas sobre la `Session`; el commit lo hace la ruta.

En pruebas se reemplaza `repositorio_registro` con un repositorio en memoria (tests/test_registro.py).
"""

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from uuid import UUID

from fastapi import Depends
from sqlalchemy import desc, exists, insert, select, update
from sqlalchemy.orm import Session

from app.db import modelos as m
from app.db.sesion import obtener_sesion

ENTIDADES_RESPALDO: list[str] = json.loads((Path(__file__).parent / "entidades.json").read_text(encoding="utf-8"))[
    "entidades"
]


@dataclass(frozen=True)
class FilaRegistro:
    nombre: str | None
    correo: str
    entidad: str | None
    canal: str | None
    registro_completo_en: datetime | None


@dataclass(frozen=True)
class UltimaAutorizacion:
    acepta: bool
    version_texto: str
    creado: datetime


class RepositorioRegistro:
    def __init__(self, sesion: Session):
        self.sesion = sesion

    def leer(self, perfil_id: UUID) -> FilaRegistro | None:
        fila = self.sesion.execute(
            select(m.Perfil.nombre, m.Perfil.correo, m.Perfil.entidad, m.Perfil.canal, m.Perfil.registro_completo_en)
            .where(m.Perfil.id == perfil_id)
        ).first()
        return FilaRegistro(*fila) if fila else None

    def ultima_autorizacion(self, perfil_id: UUID) -> UltimaAutorizacion | None:
        fila = self.sesion.execute(
            select(m.AutorizacionDatos.acepta, m.AutorizacionDatos.version_texto, m.AutorizacionDatos.creado)
            .where(m.AutorizacionDatos.perfil_id == perfil_id)
            .order_by(desc(m.AutorizacionDatos.creado), desc(m.AutorizacionDatos.id))
            .limit(1)
        ).first()
        return UltimaAutorizacion(*fila) if fila else None

    def autorizo_alguna_vez(self, perfil_id: UUID) -> bool:
        """Hay alguna fila `acepta = true` en su constancia. Como la constancia nunca se borra, dice si ya completó
        el registro antes, aunque después haya retirado la autorización (decide el correo de bienvenida)."""
        return bool(
            self.sesion.scalar(
                select(
                    exists().where(
                        m.AutorizacionDatos.perfil_id == perfil_id, m.AutorizacionDatos.acepta.is_(True)
                    )
                )
            )
        )

    def guardar(
        self, perfil_id: UUID, nombre: str, entidad: str | None, canal: str | None, completo_en: datetime | None
    ) -> None:
        self.sesion.execute(
            update(m.Perfil)
            .where(m.Perfil.id == perfil_id)
            .values(nombre=nombre, entidad=entidad, canal=canal, registro_completo_en=completo_en)
        )

    def quitar_completo(self, perfil_id: UUID) -> None:
        self.sesion.execute(update(m.Perfil).where(m.Perfil.id == perfil_id).values(registro_completo_en=None))

    def agregar_autorizacion(self, perfil_id: UUID, version: str, acepta: bool, user_agent: str | None) -> None:
        """Siempre agrega: la constancia nunca se sobrescribe."""
        self.sesion.execute(
            insert(m.AutorizacionDatos).values(
                perfil_id=perfil_id, version_texto=version, acepta=acepta, user_agent=user_agent
            )
        )

    def entidades(self) -> list[str]:
        nombres = list(self.sesion.scalars(select(m.Entidad.nombre).order_by(m.Entidad.nombre)))
        return nombres or list(ENTIDADES_RESPALDO)

    def confirmar(self) -> None:
        self.sesion.commit()


def repositorio_registro(sesion: Session = Depends(obtener_sesion)) -> RepositorioRegistro:
    return RepositorioRegistro(sesion)

"""Lecturas del panel de aprendizaje. Solo lee; en las pruebas se reemplaza por uno en memoria."""

from collections import defaultdict
from collections.abc import Iterable
from datetime import date
from uuid import UUID

from fastapi import Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.modelos import Dominio, Entidad, Habilidad, Perfil, Servidor
from app.db.sesion import obtener_sesion
from app.gamificacion.encuesta import RespuestaEncuesta
from app.gamificacion.reglas import Actividad
from app.gamificacion.repositorio import RepositorioGamificacion
from app.motor.bkt import DECIMALES
from app.panel.agregados import HabilidadInfo, Persona
from app.practica.racha import hoy_en_bogota


class RepositorioPanel:
    def __init__(self, sesion: Session):
        self.sesion = sesion
        self._gamificacion = RepositorioGamificacion(sesion)

    def personas_reales(self) -> list[Persona]:
        """Quienes practican: perfiles con rol usuario y su servidor (la cuenta demo cuenta como una persona)."""
        consulta = (
            select(Servidor.id, Entidad.nombre)
            .join(Perfil, Perfil.servidor_id == Servidor.id)
            .outerjoin(Entidad, Entidad.id == Servidor.entidad_id)
            .where(Perfil.rol == "usuario", Servidor.sintetico.is_(False))
        )
        return [Persona(str(id_), entidad, False) for id_, entidad in self.sesion.execute(consulta).all()]

    def sinteticos(self) -> list[Persona]:
        consulta = (
            select(Servidor.id, Entidad.nombre)
            .outerjoin(Entidad, Entidad.id == Servidor.entidad_id)
            .where(Servidor.sintetico.is_(True))
        )
        return [Persona(str(id_), entidad, True) for id_, entidad in self.sesion.execute(consulta).all()]

    def entidades(self) -> list[str]:
        return list(self.sesion.execute(select(Entidad.nombre).order_by(Entidad.nombre)).scalars())

    def habilidades(self) -> list[HabilidadInfo]:
        consulta = select(Habilidad.id, Habilidad.nombre, Habilidad.dimension).order_by(Habilidad.id)
        return [HabilidadInfo(*fila) for fila in self.sesion.execute(consulta).all()]

    def actividades(self, claves: Iterable[str]) -> dict[str, list[Actividad]]:
        por_id = self._gamificacion.actividades(UUID(c) for c in claves)
        return {str(k): v for k, v in por_id.items()}

    def dominios(self, claves: Iterable[str]) -> dict[str, dict[str, tuple[float, int]]]:
        ids = [UUID(c) for c in claves]
        salida: dict[str, dict[str, tuple[float, int]]] = defaultdict(dict)
        if not ids:
            return salida
        consulta = select(Dominio.servidor_id, Dominio.habilidad_id, Dominio.p_dominio, Dominio.intentos).where(
            Dominio.servidor_id.in_(ids)
        )
        for servidor_id, habilidad, p, intentos in self.sesion.execute(consulta).all():
            salida[str(servidor_id)][habilidad] = (round(float(p), DECIMALES), intentos)
        return salida


    def logros(self, claves: Iterable[str]) -> dict[str, date]:
        """El primer logro de cada persona: la primera vez que dominó una habilidad (P(L) de 0,95 o más)."""
        ids = [UUID(c) for c in claves]
        if not ids:
            return {}
        consulta = (
            select(Dominio.servidor_id, func.min(Dominio.dominada_en))
            .where(Dominio.servidor_id.in_(ids), Dominio.dominada_en.is_not(None))
            .group_by(Dominio.servidor_id)
        )
        return {str(s): hoy_en_bogota(cuando) for s, cuando in self.sesion.execute(consulta).all() if cuando}

    def encuestas(self, claves: Iterable[str]) -> dict[str, list[RespuestaEncuesta]]:
        por_id = self._gamificacion.encuestas(UUID(c) for c in claves)
        return {str(k): v for k, v in por_id.items()}


def repositorio_panel(sesion: Session = Depends(obtener_sesion)) -> RepositorioPanel:
    return RepositorioPanel(sesion)

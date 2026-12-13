"""Acceso a la base de la sesión diaria (tablas `planes_sesion` y `linucb_brazos`, migración 0009).

Lee el dominio, los eventos y el canal; no escribe en `juego` ni en `dominio`. Las escrituras van con las tablas
(Core), como en el motor, y sirven igual en Postgres y en SQLite (las pruebas).
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

from fastapi import Depends
from sqlalchemy import insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.modelos import BrazoLinUCB, Dominio, Evento, PlanSesion, Servidor
from app.db.sesion import obtener_sesion
from app.motor.bkt import DECIMALES
from app.motor.repositorio import RepositorioMotor
from app.motor.selector import FilaHistorial
from app.sesion.hechos import TIPOS, EventoDia
from app.sesion.linucb import Brazo
from app.sesion.plan import MomentoPlan

PLANES, BRAZOS = PlanSesion.__table__, BrazoLinUCB.__table__


def _utc(momento: datetime | None) -> datetime | None:
    """SQLite devuelve fechas sin zona: son UTC."""
    if momento is None or momento.tzinfo is not None:
        return momento
    return momento.replace(tzinfo=UTC)


@dataclass(frozen=True)
class FilaDominio:
    p_dominio: float
    intentos: int
    dominada_en: datetime | None
    actualizado: datetime | None


@dataclass(frozen=True)
class FilaPlan:
    id: int | None  # None: plan sin guardar (persona sin servidor todavía)
    momento: str
    juego: str
    habilidad_id: str
    motivo: str
    contexto: list[float]
    p_antes: float
    hecho: datetime | None = None
    recompensa: float | None = None


class RepositorioSesion:
    def __init__(self, sesion: Session):
        self.sesion = sesion
        self._motor = RepositorioMotor(sesion)

    # Lo que ya sabe el motor -------------------------------------------------------------------

    def servidor_de(self, perfil_id: UUID) -> UUID | None:
        return self._motor.servidor_de(perfil_id)

    def habilidades(self) -> dict[str, str]:
        return dict(self._motor.habilidades())

    def dimensiones(self) -> dict[str, str]:
        return self._motor.dimensiones()

    def historial(self, servidor_id: UUID) -> list[FilaHistorial]:
        return self._motor.historial(servidor_id)

    def dominio(self, servidor_id: UUID) -> dict[str, FilaDominio]:
        consulta = select(
            Dominio.habilidad_id, Dominio.p_dominio, Dominio.intentos, Dominio.dominada_en, Dominio.actualizado
        ).where(Dominio.servidor_id == servidor_id)
        return {
            h: FilaDominio(round(float(p), DECIMALES), intentos, _utc(dominada), _utc(actualizado))
            for h, p, intentos, dominada, actualizado in self.sesion.execute(consulta).all()
        }

    def canal(self, servidor_id: UUID) -> str | None:
        return self.sesion.scalar(select(Servidor.canal).where(Servidor.id == servidor_id))

    # Eventos -----------------------------------------------------------------------------------

    def eventos(self, perfil_id: UUID, desde: datetime, hasta: datetime) -> list[EventoDia]:
        """Los eventos de práctica (`juego_completado` y `respuesta_pregunta`) de la persona en [desde, hasta)."""
        consulta = (
            select(Evento.tipo, Evento.creado, Evento.datos)
            .where(Evento.perfil_id == perfil_id, Evento.tipo.in_(TIPOS), Evento.creado >= desde, Evento.creado < hasta)
            .order_by(Evento.creado, Evento.id)
        )
        return [EventoDia(tipo, _utc(creado), datos or {}) for tipo, creado, datos in self.sesion.execute(consulta).all()]

    # Plan del día ------------------------------------------------------------------------------

    def plan(self, servidor_id: UUID, fecha: date) -> dict[str, FilaPlan]:
        consulta = select(
            PlanSesion.id, PlanSesion.momento, PlanSesion.juego, PlanSesion.habilidad_id, PlanSesion.motivo,
            PlanSesion.contexto, PlanSesion.p_antes, PlanSesion.hecho, PlanSesion.recompensa,
        ).where(PlanSesion.servidor_id == servidor_id, PlanSesion.fecha == fecha)
        filas = self.sesion.execute(consulta).all()
        return {
            f.momento: FilaPlan(
                f.id, f.momento, f.juego, f.habilidad_id, f.motivo, [float(x) for x in f.contexto],
                round(float(f.p_antes), DECIMALES), _utc(f.hecho), f.recompensa,
            )
            for f in filas
        }

    def reto_anterior(self, servidor_id: UUID, fecha: date) -> str | None:
        """El juego del último reto planeado antes de `fecha`."""
        consulta = (
            select(PlanSesion.juego)
            .where(PlanSesion.servidor_id == servidor_id, PlanSesion.momento == "reto", PlanSesion.fecha < fecha)
            .order_by(PlanSesion.fecha.desc())
            .limit(1)
        )
        return self.sesion.scalar(consulta)

    def guardar_plan(self, servidor_id: UUID, fecha: date, momentos: list[MomentoPlan]) -> None:
        """Guarda los momentos que falten. Si otra solicitud ya los guardó (la llave única), quedan los de ella."""
        for m in momentos:
            fila: dict[str, Any] = {
                "servidor_id": servidor_id, "fecha": fecha, "momento": m.momento, "juego": m.juego,
                "habilidad_id": m.habilidad_id, "motivo": m.motivo, "contexto": m.contexto, "p_antes": m.p_antes,
            }
            try:
                with self.sesion.begin_nested():
                    self.sesion.execute(insert(PLANES).values(**fila))
            except IntegrityError:
                pass  # ya estaba

    def marcar_hecho(self, plan_id: int, hecho: datetime, recompensa: float) -> bool:
        """Marca el momento como hecho con su recompensa. False si otra solicitud ya lo marcó."""
        sentencia = (
            update(PLANES)
            .where(PLANES.c.id == plan_id, PLANES.c.hecho.is_(None))
            .values(hecho=hecho, recompensa=recompensa)
        )
        return self.sesion.execute(sentencia).rowcount == 1

    # LinUCB ------------------------------------------------------------------------------------

    def brazos(self) -> dict[tuple[str, str], Brazo]:
        consulta = select(BrazoLinUCB.momento, BrazoLinUCB.juego, BrazoLinUCB.a_inv, BrazoLinUCB.b, BrazoLinUCB.n)
        return {(m, j): Brazo(a_inv, b, n) for m, j, a_inv, b, n in self.sesion.execute(consulta).all()}

    def brazo_para_actualizar(self, momento: str, juego: str, d: int) -> Brazo:
        """El brazo, bloqueado hasta confirmar. Si no existe, lo crea con A⁻¹ = I y b = 0."""
        nuevo = Brazo.nuevo(d)
        try:
            with self.sesion.begin_nested():
                self.sesion.execute(insert(BRAZOS).values(momento=momento, juego=juego, a_inv=nuevo.a_inv, b=nuevo.b, n=0))
        except IntegrityError:
            pass
        consulta = (
            select(BrazoLinUCB.a_inv, BrazoLinUCB.b, BrazoLinUCB.n)
            .where(BrazoLinUCB.momento == momento, BrazoLinUCB.juego == juego)
            .with_for_update()
        )
        a_inv, b, n = self.sesion.execute(consulta).one()
        return Brazo(a_inv, b, n) if len(b) == d else nuevo  # si cambió el contexto, el brazo vuelve a empezar

    def guardar_brazo(self, momento: str, juego: str, brazo: Brazo, ahora: datetime) -> None:
        sentencia = (
            update(BRAZOS)
            .where(BRAZOS.c.momento == momento, BRAZOS.c.juego == juego)
            .values(a_inv=brazo.a_inv, b=brazo.b, n=brazo.n, actualizado=ahora)
        )
        self.sesion.execute(sentencia)

    def confirmar(self) -> None:
        self.sesion.commit()


def repositorio_sesion(sesion: Session = Depends(obtener_sesion)) -> RepositorioSesion:
    """Dependencia de FastAPI. En pruebas se reemplaza con dependency_overrides."""
    return RepositorioSesion(sesion)

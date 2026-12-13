"""Acceso a la base de los juegos de confianza: tablas de la migración 0008, `servidores` (sorteo del pop-up) y
`eventos` (bonus de fichas y pop-up mostrado).

Las rutas lo reciben con `Depends(repositorio_confianza)`; en las pruebas se reemplaza por uno en memoria con los
mismos métodos. Nada aquí confirma salvo `confirmar()`: la ruta decide cuándo. Las escrituras van con las tablas
(Core), como en la práctica y el motor.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import Depends
from sqlalchemy import delete, exists, func, insert, select, update
from sqlalchemy.dialects.postgresql import insert as insert_pg
from sqlalchemy.orm import Session

from app.confianza.emparejamiento import Jugada
from app.db.modelos import (
    ConsentimientoConfianza,
    DecisionConfianza,
    Evento,
    InicioPractica,
    Perfil,
    ResultadoConfianza,
    Servidor,
)
from app.db.sesion import obtener_sesion
from app.practica.repositorio import RepositorioPractica

CONSENTIMIENTOS, DECISIONES, RESULTADOS, INICIOS, EVENTOS, SERVIDORES = (
    m.__table__
    for m in (ConsentimientoConfianza, DecisionConfianza, ResultadoConfianza, InicioPractica, Evento, Servidor)
)
EVENTO_POPUP = "popup_mostrado"
EVENTO_POPUP_RESPUESTA = "popup_respuesta"


@dataclass(frozen=True)
class FilaDecision:
    """Una decisión de la persona, con su resultado si ya se pagó."""

    id: int
    ronda: str
    juego: str
    decision: dict[str, Any]
    creado: datetime
    fichas: int | None = None
    detalle: dict[str, Any] | None = None
    contrapartes: list[int] | None = None
    pagado: datetime | None = None


@dataclass(frozen=True)
class FilaPendiente:
    """Una decisión real sin resultado (para el pago de todos, desde el cron)."""

    id: int
    juego: str
    creado: datetime
    es_demo: bool


class RepositorioConfianza:
    def __init__(self, sesion: Session):
        self.sesion = sesion
        self._practica = RepositorioPractica(sesion)

    # Servidor de la persona (el mismo de la práctica) ----------------------------------------------

    def servidor_de(self, perfil_id: UUID, bloquear: bool = False) -> UUID | None:
        return self._practica.servidor_de(perfil_id, bloquear)

    def crear_servidor(self, perfil_id: UUID, alias: str) -> UUID:
        return self._practica.crear_servidor(perfil_id, alias)

    def perfil_de(self, servidor_id: UUID) -> UUID | None:
        """El perfil de un servidor (los sintéticos no tienen)."""
        return self.sesion.execute(select(Perfil.id).where(Perfil.servidor_id == servidor_id)).scalar_one_or_none()

    # Consentimiento ------------------------------------------------------------------------------

    def consentimiento(self, servidor_id: UUID) -> str | None:
        """La versión del texto que aceptó, o None si nunca aceptó."""
        consulta = select(ConsentimientoConfianza.version).where(ConsentimientoConfianza.servidor_id == servidor_id)
        return self.sesion.execute(consulta).scalar_one_or_none()

    def guardar_consentimiento(self, servidor_id: UUID, version: str, ahora: datetime) -> None:
        sentencia = insert_pg(CONSENTIMIENTOS).values(servidor_id=servidor_id, version=version, aceptado=ahora)
        sentencia = sentencia.on_conflict_do_update(
            index_elements=[CONSENTIMIENTOS.c.servidor_id],
            set_={"version": sentencia.excluded.version, "aceptado": sentencia.excluded.aceptado},
        )
        self.sesion.execute(sentencia)

    # Decisiones ----------------------------------------------------------------------------------

    def decisiones_de(self, servidor_id: UUID) -> list[FilaDecision]:
        """Todas sus decisiones, de la más antigua a la más reciente, con su resultado si ya lo hay."""
        consulta = (
            select(
                DecisionConfianza.id,
                DecisionConfianza.ronda,
                DecisionConfianza.juego,
                DecisionConfianza.decision,
                DecisionConfianza.creado,
                ResultadoConfianza.fichas,
                ResultadoConfianza.detalle,
                ResultadoConfianza.contrapartes,
                ResultadoConfianza.creado,
            )
            .outerjoin(ResultadoConfianza, ResultadoConfianza.decision_id == DecisionConfianza.id)
            .where(DecisionConfianza.servidor_id == servidor_id)
            .order_by(DecisionConfianza.creado, DecisionConfianza.id)
        )
        return [FilaDecision(*fila) for fila in self.sesion.execute(consulta).all()]

    def crear_decision(
        self, servidor_id: UUID, ronda: str, juego: str, decision: dict[str, Any], ahora: datetime
    ) -> int | None:
        """La guarda y devuelve su id; si ya había una para esa ronda y ese juego, no cambia nada y devuelve None."""
        sentencia = (
            insert_pg(DECISIONES)
            .values(servidor_id=servidor_id, ronda=ronda, juego=juego, decision=decision, creado=ahora)
            .on_conflict_do_nothing(constraint="decisiones_confianza_servidor_id_ronda_juego_key")
            .returning(DECISIONES.c.id)
        )
        return self.sesion.execute(sentencia).scalar_one_or_none()

    def reemplazar_decision(self, decision_id: int, decision: dict[str, Any], ahora: datetime) -> None:
        """Solo la cuenta demo: cambia la decisión y borra su resultado, para volver a pagarla."""
        self.sesion.execute(delete(RESULTADOS).where(RESULTADOS.c.decision_id == decision_id))
        self.sesion.execute(
            update(DECISIONES).where(DECISIONES.c.id == decision_id).values(decision=decision, creado=ahora)
        )

    # Emparejamiento y pago -----------------------------------------------------------------------

    def jugadas(self, juego: str) -> list[Jugada]:
        """Todas las decisiones de un juego que pueden ser contraparte, con su entidad y si ya se pagaron.

        `lista` queda en False: la calcula el servicio con el reloj. Una decisión es sintética si lo es ella o su
        servidor; las de la cuenta demo vienen marcadas para que nadie se empareje con ellas."""
        pagada = exists().where(ResultadoConfianza.decision_id == DecisionConfianza.id)
        consulta = (
            select(
                DecisionConfianza.id,
                DecisionConfianza.servidor_id,
                Servidor.entidad_id,
                DecisionConfianza.ronda,
                DecisionConfianza.juego,
                DecisionConfianza.decision,
                (DecisionConfianza.sintetico | Servidor.sintetico).label("sintetico"),
                pagada.label("pagada"),
                func.coalesce(Perfil.es_demo, False).label("es_demo"),
                DecisionConfianza.creado,
            )
            .join(Servidor, Servidor.id == DecisionConfianza.servidor_id)
            .outerjoin(Perfil, Perfil.servidor_id == DecisionConfianza.servidor_id)
            .where(DecisionConfianza.juego == juego)
        )
        return [
            Jugada(f.id, f.servidor_id, f.entidad_id, f.ronda, f.juego, f.decision, bool(f.sintetico),
                   pagada=bool(f.pagada), es_demo=bool(f.es_demo), creado=f.creado)
            for f in self.sesion.execute(consulta).all()
        ]

    def pendientes(self) -> list[FilaPendiente]:
        """Decisiones de personas reales sin resultado, de la más antigua a la más reciente: las que el cron paga."""
        consulta = (
            select(DecisionConfianza.id, DecisionConfianza.juego, DecisionConfianza.creado,
                   func.coalesce(Perfil.es_demo, False))
            .join(Servidor, Servidor.id == DecisionConfianza.servidor_id)
            .outerjoin(Perfil, Perfil.servidor_id == DecisionConfianza.servidor_id)
            .where(
                ~DecisionConfianza.sintetico,
                ~Servidor.sintetico,
                ~exists().where(ResultadoConfianza.decision_id == DecisionConfianza.id),
            )
            .order_by(DecisionConfianza.creado, DecisionConfianza.id)
        )
        return [FilaPendiente(*fila) for fila in self.sesion.execute(consulta).all()]

    def guardar_resultado(
        self, decision_id: int, contrapartes: list[int], fichas: int, detalle: dict[str, Any], ahora: datetime
    ) -> bool:
        """Guarda el pago. Si la decisión ya tenía resultado (otra solicitud llegó antes), no cambia nada y devuelve
        False: el pago es idempotente."""
        sentencia = (
            insert_pg(RESULTADOS)
            .values(decision_id=decision_id, contrapartes=contrapartes, fichas=fichas, detalle=detalle, creado=ahora)
            .on_conflict_do_nothing(index_elements=[RESULTADOS.c.decision_id])
            .returning(RESULTADOS.c.id)
        )
        return self.sesion.execute(sentencia).scalar_one_or_none() is not None

    # Eventos -------------------------------------------------------------------------------------

    def registrar_evento(self, perfil_id: UUID, tipo: str, datos: dict[str, Any], creado: datetime) -> None:
        self.sesion.execute(insert(EVENTOS).values(perfil_id=perfil_id, tipo=tipo, datos=datos, creado=creado))

    def popup_mostrado_desde(self, perfil_id: UUID, desde: datetime) -> bool:
        consulta = select(
            exists().where(Evento.perfil_id == perfil_id, Evento.tipo == EVENTO_POPUP, Evento.creado >= desde)
        )
        return bool(self.sesion.execute(consulta).scalar())

    # Pop-up aleatorio (D17) y práctica ------------------------------------------------------------

    def sorteo(self, servidor_id: UUID) -> bool | None:
        """La Z de la persona: True o False, o None si todavía no se sorteó."""
        consulta = select(Servidor.pop_up_asignado).where(Servidor.id == servidor_id)
        return self.sesion.execute(consulta).scalar_one_or_none()

    def guardar_sorteo(self, servidor_id: UUID, asignado: bool, ahora: datetime) -> bool:
        """Escribe la Z solo si todavía no estaba: se sortea una sola vez, aunque lleguen dos solicitudes juntas.
        Devuelve la Z que quedó guardada."""
        self.sesion.execute(
            update(SERVIDORES)
            .where(SERVIDORES.c.id == servidor_id, SERVIDORES.c.pop_up_asignado.is_(None))
            .values(pop_up_asignado=asignado, pop_up_sorteado=ahora)
        )
        return bool(self.sorteo(servidor_id))

    def crear_inicio(self, servidor_id: UUID, origen: str, ahora: datetime) -> None:
        self.sesion.execute(insert(INICIOS).values(servidor_id=servidor_id, origen=origen, creado=ahora))

    def confirmar(self) -> None:
        self.sesion.commit()


def repositorio_confianza(sesion: Session = Depends(obtener_sesion)) -> RepositorioConfianza:
    """Dependencia de FastAPI. En pruebas se reemplaza con dependency_overrides."""
    return RepositorioConfianza(sesion)

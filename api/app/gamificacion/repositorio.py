"""Acceso a la base del hábito: lee eventos y casos autoevaluados, y guarda la liga, la preferencia D23 y la copia
de la racha y la XP en `juego` (para que GET /v1/juego y GET /v1/yo muestren lo mismo).

Las rutas lo reciben con `Depends(repositorio_gamificacion)`; en las pruebas se reemplaza por uno en memoria con los
mismos métodos. Nada aquí confirma la transacción salvo `confirmar()`.
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any
from uuid import UUID

from fastapi import Depends
from sqlalchemy import func, insert, select, update
from sqlalchemy.dialects.postgresql import insert as insert_pg
from sqlalchemy.orm import Session

from app.db.modelos import (
    EncuestaSatisfaccion,
    Evento,
    Juego,
    LigaSemanal,
    Perfil,
    PreferenciasJuego,
    Respuesta,
    Servidor,
)
from app.db.sesion import obtener_sesion
from app.gamificacion.encuesta import RespuestaEncuesta
from app.gamificacion.liga import TAMANO_GRUPO, Sintetico
from app.gamificacion.reglas import TIPOS_EVENTO, Actividad, actividad_de_evento
from app.practica.repositorio import RepositorioPractica

EVENTOS, JUEGO, LIGA, PREFERENCIAS = (m.__table__ for m in (Evento, Juego, LigaSemanal, PreferenciasJuego))


@dataclass(frozen=True)
class FilaLiga:
    semana: date
    division: str
    grupo: int
    resultado: str | None = None
    posicion_final: int | None = None


@dataclass(frozen=True)
class Miembro:
    servidor_id: UUID
    alias: str


class RepositorioGamificacion:
    def __init__(self, sesion: Session):
        self.sesion = sesion
        self._practica = RepositorioPractica(sesion)

    # Servidor de la persona ---------------------------------------------------------------------

    def servidor_de(self, perfil_id: UUID, bloquear: bool = False) -> UUID | None:
        return self._practica.servidor_de(perfil_id, bloquear)

    def crear_servidor(self, perfil_id: UUID, alias: str) -> UUID:
        return self._practica.crear_servidor(perfil_id, alias)

    # Actividad ------------------------------------------------------------------------------------

    def actividades(
        self, servidor_ids: Iterable[UUID], desde: datetime | None = None, hasta: datetime | None = None
    ) -> dict[UUID, list[Actividad]]:
        """Por servidor: sus eventos que cuentan (por su perfil) y sus casos autoevaluados, en [desde, hasta)."""
        ids = list(set(servidor_ids))
        salida: dict[UUID, list[Actividad]] = defaultdict(list)
        if not ids:
            return salida
        eventos = (
            select(Perfil.servidor_id, Evento.tipo, Evento.datos, Evento.creado)
            .join(Perfil, Perfil.id == Evento.perfil_id)
            .where(Perfil.servidor_id.in_(ids), Evento.tipo.in_(TIPOS_EVENTO))
        )
        casos = select(Respuesta.servidor_id, Respuesta.creado).where(
            Respuesta.servidor_id.in_(ids), Respuesta.autoevaluacion.is_not(None)
        )
        if desde is not None:
            eventos, casos = eventos.where(Evento.creado >= desde), casos.where(Respuesta.creado >= desde)
        if hasta is not None:
            eventos, casos = eventos.where(Evento.creado < hasta), casos.where(Respuesta.creado < hasta)
        for servidor_id, tipo, datos, creado in self.sesion.execute(eventos).all():
            actividad = actividad_de_evento(tipo, datos, creado)
            if actividad is not None:
                salida[servidor_id].append(actividad)
        for servidor_id, creado in self.sesion.execute(casos).all():
            salida[servidor_id].append(Actividad("caso", creado))
        return salida

    def registrar_evento(self, perfil_id: UUID, tipo: str, datos: dict[str, Any], creado: datetime) -> None:
        self.sesion.execute(insert(EVENTOS).values(perfil_id=perfil_id, tipo=tipo, datos=datos, creado=creado))

    # Copia en `juego` -------------------------------------------------------------------------------

    def sincronizar_juego(
        self, servidor_id: UUID, racha: int, ultima_practica: date | None, xp_total: int, xp_semana: int
    ) -> bool:
        """Deja en `juego` la racha y la XP calculadas, si cambiaron. Devuelve si escribió."""
        actual = self.sesion.execute(
            select(Juego.racha, Juego.ultima_practica, Juego.xp_total, Juego.xp_semana).where(
                Juego.servidor_id == servidor_id
            )
        ).first()
        nuevo = (racha, ultima_practica, xp_total, xp_semana)
        if actual is not None and tuple(actual) == nuevo:
            return False
        valores = {"racha": racha, "ultima_practica": ultima_practica, "xp_total": xp_total, "xp_semana": xp_semana}
        sentencia = insert_pg(JUEGO).values(servidor_id=servidor_id, **valores)
        sentencia = sentencia.on_conflict_do_update(index_elements=[JUEGO.c.servidor_id], set_=valores)
        self.sesion.execute(sentencia)
        return True

    # Preferencia D23 -----------------------------------------------------------------------------

    def en_liga(self, servidor_id: UUID) -> bool:
        valor = self.sesion.execute(
            select(PreferenciasJuego.en_liga).where(PreferenciasJuego.servidor_id == servidor_id)
        ).scalar_one_or_none()
        return True if valor is None else bool(valor)

    def guardar_en_liga(self, servidor_id: UUID, en_liga: bool, ahora: datetime) -> None:
        sentencia = insert_pg(PREFERENCIAS).values(servidor_id=servidor_id, en_liga=en_liga, actualizado=ahora)
        sentencia = sentencia.on_conflict_do_update(
            index_elements=[PREFERENCIAS.c.servidor_id], set_={"en_liga": en_liga, "actualizado": ahora}
        )
        self.sesion.execute(sentencia)

    # Liga -----------------------------------------------------------------------------------------

    def membresia(self, semana: date, servidor_id: UUID) -> FilaLiga | None:
        fila = self.sesion.execute(
            select(LigaSemanal.semana, LigaSemanal.division, LigaSemanal.grupo, LigaSemanal.resultado,
                   LigaSemanal.posicion_final)
            .where(LigaSemanal.semana == semana, LigaSemanal.servidor_id == servidor_id)
        ).first()
        return FilaLiga(*fila) if fila else None

    def membresia_anterior(self, servidor_id: UUID, antes_de: date) -> FilaLiga | None:
        """La última semana en que estuvo en la liga antes de `antes_de`."""
        fila = self.sesion.execute(
            select(LigaSemanal.semana, LigaSemanal.division, LigaSemanal.grupo, LigaSemanal.resultado,
                   LigaSemanal.posicion_final)
            .where(LigaSemanal.servidor_id == servidor_id, LigaSemanal.semana < antes_de)
            .order_by(LigaSemanal.semana.desc())
            .limit(1)
        ).first()
        return FilaLiga(*fila) if fila else None

    def guardar_resultado(self, semana: date, servidor_id: UUID, resultado: str, posicion: int | None) -> None:
        self.sesion.execute(
            update(LIGA)
            .where(LIGA.c.semana == semana, LIGA.c.servidor_id == servidor_id)
            .values(resultado=resultado, posicion_final=posicion)
        )

    def grupo_con_lugar(self, semana: date, division: str) -> int:
        """El primer grupo de esa división y semana con menos de 20 personas reales; si no hay, uno nuevo."""
        conteos = dict(
            self.sesion.execute(
                select(LigaSemanal.grupo, func.count())
                .where(LigaSemanal.semana == semana, LigaSemanal.division == division)
                .group_by(LigaSemanal.grupo)
            ).all()
        )
        for grupo in sorted(conteos):
            if conteos[grupo] < TAMANO_GRUPO:
                return grupo
        return max(conteos, default=-1) + 1

    def unirse(self, semana: date, servidor_id: UUID, division: str, grupo: int, ahora: datetime) -> None:
        sentencia = insert_pg(LIGA).values(
            semana=semana, servidor_id=servidor_id, division=division, grupo=grupo, creado=ahora
        )
        self.sesion.execute(sentencia.on_conflict_do_nothing())

    def miembros(self, semana: date, division: str, grupo: int) -> list[Miembro]:
        """Las personas reales del grupo que quieren aparecer en la liga (D23)."""
        consulta = (
            select(LigaSemanal.servidor_id, Servidor.alias)
            .join(Servidor, Servidor.id == LigaSemanal.servidor_id)
            .outerjoin(PreferenciasJuego, PreferenciasJuego.servidor_id == LigaSemanal.servidor_id)
            .where(
                LigaSemanal.semana == semana,
                LigaSemanal.division == division,
                LigaSemanal.grupo == grupo,
                func.coalesce(PreferenciasJuego.en_liga, True),
            )
        )
        return [Miembro(servidor_id, alias) for servidor_id, alias in self.sesion.execute(consulta).all()]

    def sinteticos(self) -> list[Sintetico]:
        consulta = select(Servidor.id, Servidor.alias).where(Servidor.sintetico.is_(True))
        return [Sintetico(str(id_), alias) for id_, alias in self.sesion.execute(consulta).all()]

    def encuestas(self, servidor_ids: Iterable[UUID]) -> dict[UUID, list[RespuestaEncuesta]]:
        ids = list(servidor_ids)
        salida: dict[UUID, list[RespuestaEncuesta]] = defaultdict(list)
        if not ids:
            return salida
        e = EncuestaSatisfaccion
        consulta = (
            select(e.servidor_id, e.creado, e.preparado, e.valorado, e.satisfecho, e.omitida)
            .where(e.servidor_id.in_(ids))
            .order_by(e.creado)
        )
        for servidor_id, *resto in self.sesion.execute(consulta).all():
            salida[servidor_id].append(RespuestaEncuesta(*resto))
        return salida

    def guardar_encuesta(
        self, servidor_id: UUID, preparado: int | None, valorado: int | None, satisfecho: int | None,
        omitida: bool, ahora: datetime,
    ) -> None:
        self.sesion.execute(
            insert(EncuestaSatisfaccion).values(
                servidor_id=servidor_id, preparado=preparado, valorado=valorado, satisfecho=satisfecho,
                omitida=omitida, creado=ahora,
            )
        )

    def confirmar(self) -> None:
        self.sesion.commit()


def repositorio_gamificacion(sesion: Session = Depends(obtener_sesion)) -> RepositorioGamificacion:
    """Dependencia de FastAPI. En pruebas se reemplaza con dependency_overrides."""
    return RepositorioGamificacion(sesion)

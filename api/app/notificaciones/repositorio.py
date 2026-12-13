"""Acceso a la base de las notificaciones: consultas pequeñas sobre la `Session` de la solicitud.

Las rutas lo reciben con `Depends(repositorio_notificaciones)`; en las pruebas se reemplaza con
`app.dependency_overrides` por uno en memoria con los mismos métodos. Nada aquí confirma la transacción salvo
`confirmar()`: la ruta decide cuándo.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from fastapi import Depends
from sqlalchemy import and_, delete, exists, false, func, insert, or_, select, update
from sqlalchemy.dialects.postgresql import insert as insert_pg
from sqlalchemy.orm import Session

from app.db.modelos import Juego, Notificacion, Perfil, PreferenciasNotificacion, SuscripcionPush
from app.db.sesion import obtener_sesion
from app.notificaciones.despacho import Candidato, Momento, NuevoAviso
from app.notificaciones.esquemas import PreferenciasNotificacion as Preferencias
from app.notificaciones.esquemas import SuscripcionPush as EntradaSuscripcion
from app.notificaciones.push import SuscripcionGuardada

NOTIFICACIONES, SUSCRIPCIONES, PREFERENCIAS = (m.__table__ for m in (Notificacion, SuscripcionPush,
                                                                     PreferenciasNotificacion))
# Candado de transacción para que dos despachos no corran a la vez (pg_try_advisory_xact_lock).
LLAVE_DESPACHO = 2_026_121_226
MAX_SUSCRIPCIONES = 10  # por persona: los navegadores más recientes; el resto se borra
LARGO_USER_AGENT = 300


@dataclass(frozen=True)
class FilaNotificacion:
    id: UUID
    tipo: str
    titulo: str
    cuerpo: str
    url: str | None
    creada: datetime
    leida_en: datetime | None


COLUMNAS_NOTIFICACION = (Notificacion.id, Notificacion.tipo, Notificacion.titulo, Notificacion.cuerpo,
                         Notificacion.url, Notificacion.creada, Notificacion.leida_en)


def consulta_candidatos(momento: Momento):
    """Personas con rol usuario que no han practicado hoy y que quizá reciben un aviso a esta hora. Es un
    filtro amplio: la decisión final es `despacho.avisos_para`."""

    def ya_recibio(tipo: str):
        return exists().where(Notificacion.perfil_id == Perfil.id, Notificacion.tipo == tipo,
                              Notificacion.creada >= momento.inicio_del_dia)

    recordatorio_activo = func.coalesce(PreferenciasNotificacion.recordatorio_activo, True)
    toca_recordatorio = and_(recordatorio_activo, PreferenciasNotificacion.hora_recordatorio == momento.hora)
    toca_racha = and_(Juego.racha > 0, Juego.ultima_practica == momento.ayer) if momento.es_tarde else false()
    return (
        select(
            Perfil.id.label("perfil_id"),
            func.coalesce(Juego.racha, 0).label("racha"),
            Juego.ultima_practica,
            recordatorio_activo.label("recordatorio_activo"),
            PreferenciasNotificacion.hora_recordatorio,
            func.coalesce(PreferenciasNotificacion.push_activo, False).label("push_activo"),
            ya_recibio("recordatorio").label("recordatorio_hoy"),
            ya_recibio("racha_en_riesgo").label("racha_hoy"),
        )
        .select_from(Perfil)
        .outerjoin(PreferenciasNotificacion, PreferenciasNotificacion.perfil_id == Perfil.id)
        .outerjoin(Juego, Juego.servidor_id == Perfil.servidor_id)
        .where(
            Perfil.rol == "usuario",
            or_(Juego.ultima_practica.is_(None), Juego.ultima_practica < momento.hoy),
            or_(toca_recordatorio, toca_racha),
        )
        .order_by(Perfil.id)
    )


class RepositorioNotificaciones:
    def __init__(self, sesion: Session):
        self.sesion = sesion

    # Campana ----------------------------------------------------------------------------------

    def listar(self, perfil_id: UUID, limite: int) -> list[FilaNotificacion]:
        consulta = (
            select(*COLUMNAS_NOTIFICACION)
            .where(Notificacion.perfil_id == perfil_id)
            .order_by(Notificacion.creada.desc(), Notificacion.id.desc())
            .limit(limite)
        )
        return [FilaNotificacion(*f) for f in self.sesion.execute(consulta).all()]

    def contar_sin_leer(self, perfil_id: UUID) -> int:
        consulta = select(func.count()).where(Notificacion.perfil_id == perfil_id, Notificacion.leida_en.is_(None))
        return self.sesion.execute(consulta).scalar_one()

    def marcar_leida(self, perfil_id: UUID, notificacion_id: UUID, ahora: datetime) -> FilaNotificacion | None:
        """Marca como leída una notificación propia; si ya lo estaba, deja la fecha de la primera vez."""
        sentencia = (
            update(NOTIFICACIONES)
            .where(NOTIFICACIONES.c.id == notificacion_id, NOTIFICACIONES.c.perfil_id == perfil_id)
            .values(leida_en=func.coalesce(NOTIFICACIONES.c.leida_en, ahora))
            .returning(*(NOTIFICACIONES.c[c.key] for c in COLUMNAS_NOTIFICACION))
        )
        fila = self.sesion.execute(sentencia).first()
        return FilaNotificacion(*fila) if fila else None

    # Preferencias -----------------------------------------------------------------------------

    def preferencias(self, perfil_id: UUID) -> Preferencias | None:
        consulta = select(
            PreferenciasNotificacion.recordatorio_activo,
            PreferenciasNotificacion.hora_recordatorio,
            PreferenciasNotificacion.push_activo,
        ).where(PreferenciasNotificacion.perfil_id == perfil_id)
        fila = self.sesion.execute(consulta).mappings().first()
        return Preferencias.model_validate(dict(fila)) if fila else None

    def guardar_preferencias(self, perfil_id: UUID, p: Preferencias, ahora: datetime) -> None:
        valores = p.model_dump() | {"actualizado": ahora}
        sentencia = insert_pg(PREFERENCIAS).values(perfil_id=perfil_id, **valores)
        self.sesion.execute(sentencia.on_conflict_do_update(index_elements=[PREFERENCIAS.c.perfil_id], set_=valores))

    # Suscripciones push -----------------------------------------------------------------------

    def guardar_suscripcion(self, perfil_id: UUID, s: EntradaSuscripcion, user_agent: str | None) -> None:
        """Una por navegador (`endpoint` único). Si el navegador ya estaba suscrito con otra cuenta, pasa a esta:
        el push llega a quien entró por última vez en ese navegador. Deja solo las `MAX_SUSCRIPCIONES` más
        recientes de la persona."""
        # `creada` se renueva al volver a suscribirse: cuenta como la más reciente.
        valores = {"perfil_id": perfil_id, "p256dh": s.keys.p256dh, "auth": s.keys.auth,
                   "user_agent": (user_agent or "")[:LARGO_USER_AGENT] or None, "creada": func.now()}
        sentencia = insert_pg(SUSCRIPCIONES).values(endpoint=s.endpoint, **valores)
        self.sesion.execute(sentencia.on_conflict_do_update(index_elements=[SUSCRIPCIONES.c.endpoint], set_=valores))
        recientes = (
            select(SUSCRIPCIONES.c.id)
            .where(SUSCRIPCIONES.c.perfil_id == perfil_id)
            .order_by(SUSCRIPCIONES.c.creada.desc(), SUSCRIPCIONES.c.id.desc())
            .limit(MAX_SUSCRIPCIONES)
        )
        self.sesion.execute(
            delete(SUSCRIPCIONES).where(SUSCRIPCIONES.c.perfil_id == perfil_id, SUSCRIPCIONES.c.id.not_in(recientes))
        )

    def borrar_suscripcion(self, perfil_id: UUID, endpoint: str) -> None:
        """Solo la propia: con el endpoint de otra persona no pasa nada."""
        self.sesion.execute(
            delete(SUSCRIPCIONES).where(SUSCRIPCIONES.c.perfil_id == perfil_id, SUSCRIPCIONES.c.endpoint == endpoint)
        )

    # Despacho del cron ------------------------------------------------------------------------

    def bloquear_despacho(self) -> bool:
        return bool(self.sesion.execute(select(func.pg_try_advisory_xact_lock(LLAVE_DESPACHO))).scalar_one())

    def candidatos(self, momento: Momento) -> list[Candidato]:
        return [Candidato(**f) for f in self.sesion.execute(consulta_candidatos(momento)).mappings().all()]

    def crear_avisos(self, avisos: Sequence[NuevoAviso], creada: datetime) -> None:
        if avisos:
            filas = [{"id": a.id, "perfil_id": a.perfil_id, "tipo": a.tipo, "titulo": a.titulo, "cuerpo": a.cuerpo,
                      "url": a.url, "creada": creada} for a in avisos]
            self.sesion.execute(insert(NOTIFICACIONES), filas)

    def suscripciones_de(self, perfil_ids: Sequence[UUID]) -> list[SuscripcionGuardada]:
        consulta = (
            select(SuscripcionPush.perfil_id, SuscripcionPush.endpoint, SuscripcionPush.p256dh, SuscripcionPush.auth)
            .where(SuscripcionPush.perfil_id.in_(list(perfil_ids)))
            .order_by(SuscripcionPush.perfil_id, SuscripcionPush.creada)
        )
        return [SuscripcionGuardada(*f) for f in self.sesion.execute(consulta).all()]

    def borrar_suscripciones(self, endpoints: Sequence[str]) -> int:
        resultado = self.sesion.execute(delete(SUSCRIPCIONES).where(SUSCRIPCIONES.c.endpoint.in_(list(endpoints))))
        return resultado.rowcount

    def confirmar(self) -> None:
        self.sesion.commit()


def repositorio_notificaciones(sesion: Session = Depends(obtener_sesion)) -> RepositorioNotificaciones:
    """Dependencia de FastAPI. En pruebas se reemplaza con dependency_overrides."""
    return RepositorioNotificaciones(sesion)


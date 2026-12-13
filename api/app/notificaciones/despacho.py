"""El despacho de avisos que corre el cron cada hora (SPEC §5.1 y §7).

Las reglas son funciones puras (sin base, reloj ni red); `despachar` las junta con el repositorio y el push.

- **Recordatorio:** a la hora que la persona eligió (hora de Bogotá), si tiene el recordatorio activo y no ha
  practicado hoy.
- **Racha en riesgo:** en la tarde (desde las 6:00 p. m. de Bogotá) a quien tiene racha y no ha practicado hoy.
  Si el cron de las 6 falla, lo cubre el de las 7, y así hasta las 11 p. m.
- Ninguno se repite el mismo día (de Bogotá). Solo los reciben personas con rol usuario: un admin no practica.
- El push sale solo para quien tiene `push_activo`, a cada navegador suscrito. Las suscripciones que el
  servicio push da por vencidas (404 o 410) se borran.
"""

import logging
import uuid
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from typing import Any, Protocol
from uuid import UUID

from app.notificaciones.esquemas import ResultadoDespacho
from app.notificaciones.push import EnviadorPush, SuscripcionGuardada, endpoint_permitido, enviar_todos
from app.practica.racha import ZONA_BOGOTA, racha_visible

log = logging.getLogger(__name__)

HORA_RACHA_EN_RIESGO = 18  # 6:00 p. m. de Bogotá
URL_PRACTICA = "/inicio"


@dataclass(frozen=True)
class Momento:
    """Un instante visto en Bogotá: el día, la hora y el inicio de ese día (para no repetir avisos)."""

    hoy: date
    hora: int
    inicio_del_dia: datetime

    @property
    def ayer(self) -> date:
        return self.hoy - timedelta(days=1)

    @property
    def es_tarde(self) -> bool:
        return self.hora >= HORA_RACHA_EN_RIESGO


def momento_en_bogota(ahora: datetime) -> Momento:
    if ahora.tzinfo is None:
        raise ValueError("El instante debe traer zona horaria.")
    local = ahora.astimezone(ZONA_BOGOTA)
    inicio = datetime.combine(local.date(), time(0), tzinfo=ZONA_BOGOTA).astimezone(UTC)
    return Momento(hoy=local.date(), hora=local.hour, inicio_del_dia=inicio)


@dataclass(frozen=True)
class Candidato:
    """Una persona (rol usuario) que podría recibir un aviso en este despacho."""

    perfil_id: UUID
    racha: int
    ultima_practica: date | None
    recordatorio_activo: bool
    hora_recordatorio: int | None
    push_activo: bool
    recordatorio_hoy: bool  # ya recibió el recordatorio hoy
    racha_hoy: bool  # ya recibió el aviso de racha en riesgo hoy


@dataclass(frozen=True)
class NuevoAviso:
    perfil_id: UUID
    tipo: str
    titulo: str
    cuerpo: str
    url: str | None
    id: UUID | None = None

    def para_push(self) -> dict[str, Any]:
        """Lo que lee el service worker (web/public/sw.js)."""
        return {"id": str(self.id) if self.id else None, "tipo": self.tipo, "titulo": self.titulo,
                "cuerpo": self.cuerpo, "url": self.url}


def aviso_recordatorio(perfil_id: UUID) -> NuevoAviso:
    return NuevoAviso(perfil_id, "recordatorio", "¡Es hora de practicar!",
                      "Tu reto del día te espera. Son solo cinco minutos.", URL_PRACTICA)


def aviso_racha(perfil_id: UUID, racha: int) -> NuevoAviso:
    dias = "1 día" if racha == 1 else f"{racha} días"
    return NuevoAviso(perfil_id, "racha_en_riesgo", f"¡Tu racha de {dias} está en riesgo!",
                      "Practica un reto antes de la medianoche para no perderla.", URL_PRACTICA)


def practico_hoy(ultima_practica: date | None, hoy: date) -> bool:
    # Una fecha futura (relojes distintos) cuenta como hoy, igual que en la racha.
    return ultima_practica is not None and ultima_practica >= hoy


def avisos_para(c: Candidato, momento: Momento) -> list[NuevoAviso]:
    """Los avisos que le tocan a una persona en el despacho de esta hora."""
    if practico_hoy(c.ultima_practica, momento.hoy):
        return []
    avisos = []
    if c.recordatorio_activo and c.hora_recordatorio == momento.hora and not c.recordatorio_hoy:
        avisos.append(aviso_recordatorio(c.perfil_id))
    # Tiene racha en riesgo si practicó ayer; si fue anteayer o antes, ya la perdió (racha_visible da 0).
    racha = racha_visible(c.racha, c.ultima_practica, momento.hoy) if c.ultima_practica == momento.ayer else 0
    if momento.es_tarde and racha > 0 and not c.racha_hoy:
        avisos.append(aviso_racha(c.perfil_id, racha))
    return avisos


class RepositorioDespacho(Protocol):
    def bloquear_despacho(self) -> bool: ...
    def candidatos(self, momento: Momento) -> list[Candidato]: ...
    def crear_avisos(self, avisos: Sequence[NuevoAviso], creada: datetime) -> None: ...
    def suscripciones_de(self, perfil_ids: Sequence[UUID]) -> list[SuscripcionGuardada]: ...
    def borrar_suscripciones(self, endpoints: Sequence[str]) -> int: ...
    def confirmar(self) -> None: ...


def despachar(repo: RepositorioDespacho, enviador: EnviadorPush | None, ahora: datetime) -> ResultadoDespacho:
    """Crea los avisos de esta hora, manda los push y borra las suscripciones vencidas.

    Los avisos se guardan (y se suelta el candado) antes de enviar: la red no deja abierta la transacción, y un
    segundo despacho que llegue después ya los ve y no los repite."""
    momento = momento_en_bogota(ahora)
    resultado: dict[str, Any] = {"fecha": momento.hoy, "hora": momento.hora, "push_disponible": enviador is not None}
    vacio = {"recordatorios": 0, "rachas_en_riesgo": 0, "push_enviados": 0, "push_fallidos": 0,
             "push_bloqueados": 0, "suscripciones_borradas": 0}

    if not repo.bloquear_despacho():  # otro despacho está corriendo
        repo.confirmar()
        return ResultadoDespacho(**resultado, **vacio, ocupado=True)

    candidatos = repo.candidatos(momento)
    con_push = {c.perfil_id for c in candidatos if c.push_activo}
    # El id se pone aquí (y no en la base) para mandarlo en el push sin volver a leer la tabla.
    avisos = [replace(a, id=uuid.uuid4()) for c in candidatos for a in avisos_para(c, momento)]
    repo.crear_avisos(avisos, ahora)  # con el mismo reloj con que se revisa si ya se avisó hoy
    por_tipo = Counter(a.tipo for a in avisos)

    envios: list[tuple[SuscripcionGuardada, dict[str, Any]]] = []
    bloqueadas: set[str] = set()
    destinatarios = sorted({a.perfil_id for a in avisos} & con_push)
    if enviador is not None and destinatarios:
        suscripciones: dict[UUID, list[SuscripcionGuardada]] = {}
        for s in repo.suscripciones_de(destinatarios):
            if endpoint_permitido(s.endpoint):
                suscripciones.setdefault(s.perfil_id, []).append(s)
            else:  # guardada antes de la lista de servicios (o a mano): no se le pega y se borra
                bloqueadas.add(s.endpoint)
        envios = [(s, a.para_push()) for a in avisos for s in suscripciones.get(a.perfil_id, [])]
    repo.confirmar()

    resultados = enviar_todos(enviador, envios) if enviador is not None else []
    vencidas = {s.endpoint for (s, _), r in zip(envios, resultados, strict=True) if r == "vencida"}
    borradas = 0
    if vencidas or bloqueadas:
        borradas = repo.borrar_suscripciones(sorted(vencidas | bloqueadas))
        repo.confirmar()
    if bloqueadas:
        log.warning("Se borraron %d suscripciones de servicios push fuera de la lista.", len(bloqueadas))

    conteo = Counter(resultados)
    return ResultadoDespacho(
        **resultado,
        ocupado=False,
        recordatorios=por_tipo["recordatorio"],
        rachas_en_riesgo=por_tipo["racha_en_riesgo"],
        push_enviados=conteo["enviado"],
        push_fallidos=conteo["fallido"],
        push_bloqueados=len(bloqueadas),
        suscripciones_borradas=borradas,
    )


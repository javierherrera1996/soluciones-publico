"""Notificaciones (HAC-26, SPEC §5.1 y §14; contratos/README.md).

GET    /v1/notificaciones                    los dos roles -> lista_notificaciones
POST   /v1/notificaciones/{id}/leida         los dos roles -> notificacion
GET    /v1/notificaciones/preferencias       los dos roles -> preferencias_notificacion
PUT    /v1/notificaciones/preferencias       los dos roles -> preferencias_notificacion
GET    /v1/notificaciones/clave              los dos roles -> clave_push (sin llaves VAPID, NO_DISPONIBLE)
POST   /v1/notificaciones/suscripcion        los dos roles -> 204
DELETE /v1/notificaciones/suscripcion        los dos roles -> 204
POST   /v1/interno/notificaciones/despachar  el cron, con X-Cron-Secreto -> conteos

Cada persona ve y cambia solo lo suyo: el perfil sale del token, nunca de lo que mande el front. La cuenta demo
también puede (son sus propios avisos).
"""

import hmac
from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Response

from app.auth import usuario_actual
from app.config import config
from app.errores import ErrorApi
from app.esquemas import Perfil
from app.notificaciones.despacho import despachar
from app.notificaciones.esquemas import (
    PREFERENCIAS_POR_DEFECTO,
    ClavePush,
    ListaNotificaciones,
    Notificacion,
    PreferenciasNotificacion,
    ResultadoDespacho,
    SuscripcionPush,
)
from app.notificaciones.push import EnviadorPush, clave_publica, endpoint_permitido, enviador_push
from app.notificaciones.repositorio import FilaNotificacion, RepositorioNotificaciones, repositorio_notificaciones

router = APIRouter(tags=["notificaciones"])
LIMITE_LISTA = 50  # la campana muestra las 50 más recientes; `sin_leer` cuenta todas
MENSAJE_SERVICIO_NO_PERMITIDO = "No reconocemos el servicio de avisos de este navegador. Prueba con otro navegador."


def instante_actual() -> datetime:
    """Dependencia: el instante actual, con zona horaria. En pruebas se reemplaza para fijar el día y la hora."""
    return datetime.now(UTC)


def _notificacion(f: FilaNotificacion) -> Notificacion:
    return Notificacion(id=f.id, tipo=f.tipo, titulo=f.titulo, cuerpo=f.cuerpo, url=f.url, creada=f.creada,
                        leida=f.leida_en is not None)


@router.get("/v1/notificaciones", response_model=ListaNotificaciones)
def listar(
    perfil: Perfil = Depends(usuario_actual),
    repo: RepositorioNotificaciones = Depends(repositorio_notificaciones),
) -> ListaNotificaciones:
    """Las más recientes primero y cuántas hay sin leer en total."""
    notificaciones = [_notificacion(f) for f in repo.listar(perfil.id, LIMITE_LISTA)]
    return ListaNotificaciones(notificaciones=notificaciones, sin_leer=repo.contar_sin_leer(perfil.id))


@router.post("/v1/notificaciones/{notificacion_id}/leida", response_model=Notificacion)
def marcar_leida(
    notificacion_id: UUID,
    perfil: Perfil = Depends(usuario_actual),
    repo: RepositorioNotificaciones = Depends(repositorio_notificaciones),
    ahora: datetime = Depends(instante_actual),
) -> Notificacion:
    """Marca como leída una notificación propia. Repetirlo no cambia nada; la de otra persona da NO_ENCONTRADO."""
    fila = repo.marcar_leida(perfil.id, notificacion_id, ahora)
    if fila is None:
        raise ErrorApi("NO_ENCONTRADO", "No encontramos ese aviso.")
    repo.confirmar()
    return _notificacion(fila)


@router.get("/v1/notificaciones/preferencias", response_model=PreferenciasNotificacion)
def leer_preferencias(
    perfil: Perfil = Depends(usuario_actual),
    repo: RepositorioNotificaciones = Depends(repositorio_notificaciones),
) -> PreferenciasNotificacion:
    """Sin guardar nunca: recordatorio activo, sin hora y sin push."""
    return repo.preferencias(perfil.id) or PREFERENCIAS_POR_DEFECTO


@router.put("/v1/notificaciones/preferencias", response_model=PreferenciasNotificacion)
def guardar_preferencias(
    entrada: PreferenciasNotificacion,
    perfil: Perfil = Depends(usuario_actual),
    repo: RepositorioNotificaciones = Depends(repositorio_notificaciones),
    ahora: datetime = Depends(instante_actual),
) -> PreferenciasNotificacion:
    """Reemplaza las tres preferencias y devuelve lo guardado."""
    repo.guardar_preferencias(perfil.id, entrada, ahora)
    repo.confirmar()
    return entrada


@router.get("/v1/notificaciones/clave", response_model=ClavePush)
def leer_clave(_: Perfil = Depends(usuario_actual)) -> ClavePush:
    """La llave pública VAPID para `pushManager.subscribe`. Sin las llaves configuradas, NO_DISPONIBLE."""
    clave = clave_publica(config())
    if clave is None:
        raise ErrorApi("NO_DISPONIBLE")
    return ClavePush(clave_publica=clave)


@router.post("/v1/notificaciones/suscripcion", status_code=204, response_class=Response)
def suscribir(
    entrada: SuscripcionPush,
    perfil: Perfil = Depends(usuario_actual),
    repo: RepositorioNotificaciones = Depends(repositorio_notificaciones),
    user_agent: str | None = Header(None),
) -> Response:
    """Guarda la suscripción de este navegador (o la actualiza si ya estaba). Solo de servicios push conocidos:
    el despacho le hace POST al `endpoint`, y no puede ser una máquina cualquiera (SSRF)."""
    if not endpoint_permitido(entrada.endpoint):
        raise ErrorApi("VALIDACION", MENSAJE_SERVICIO_NO_PERMITIDO)
    repo.guardar_suscripcion(perfil.id, entrada, user_agent)
    repo.confirmar()
    return Response(status_code=204)


@router.delete("/v1/notificaciones/suscripcion", status_code=204, response_class=Response)
def desuscribir(
    entrada: SuscripcionPush,
    perfil: Perfil = Depends(usuario_actual),
    repo: RepositorioNotificaciones = Depends(repositorio_notificaciones),
) -> Response:
    """Borra la suscripción de este navegador. Si no existía (o es de otra persona), igual responde 204."""
    repo.borrar_suscripcion(perfil.id, entrada.endpoint)
    repo.confirmar()
    return Response(status_code=204)


def verificar_cron(x_cron_secreto: str | None = Header(None, alias="X-Cron-Secreto")) -> None:
    """Dependencia: sin CRON_SECRETO, NO_DISPONIBLE; con otro valor (o sin encabezado), NO_AUTENTICADO.
    Se compara en tiempo constante."""
    esperado = config().cron_secreto
    if not esperado:
        raise ErrorApi("NO_DISPONIBLE")
    if x_cron_secreto is None or not hmac.compare_digest(x_cron_secreto.encode(), esperado.encode()):
        raise ErrorApi("NO_AUTENTICADO", "Falta el secreto del cron o no es válido.")


@router.post(
    "/v1/interno/notificaciones/despachar",
    response_model=ResultadoDespacho,
    dependencies=[Depends(verificar_cron)],
    include_in_schema=False,  # sin contrato: solo lo llama el cron
)
def despachar_avisos(
    repo: RepositorioNotificaciones = Depends(repositorio_notificaciones),
    enviador: EnviadorPush | None = Depends(enviador_push),
    ahora: datetime = Depends(instante_actual),
) -> ResultadoDespacho:
    """Corre cada hora: crea el recordatorio y el aviso de racha en riesgo que tocan y manda los push."""
    return despachar(repo, enviador, ahora)

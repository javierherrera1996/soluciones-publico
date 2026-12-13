"""Rutas de práctica del sprint 1 (SPEC §5.1, §7 y §14; contratos/README.md).

`/v1/yo` es de los dos roles; las demás son solo del rol usuario (un admin recibe SIN_PERMISO).
Cada persona ve y escribe solo lo suyo: su servidor sale de su perfil, nunca de lo que mande el front.
"""

from dataclasses import replace
from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends

from app.auth import requiere_rol, usuario_actual
from app.errores import ErrorApi
from app.esquemas import Perfil
from app.motor.servicio import MotorPractica, motor_practica
from app.practica.esquemas import (
    LIGA_INICIAL,
    META_DIARIA,
    Autoevaluacion,
    Caso,
    EstadoJuego,
    NuevaRespuesta,
    RespuestaCreada,
    Rubrica,
    Yo,
)
from app.practica.racha import hoy_en_bogota, racha_tras_practicar, racha_visible
from app.practica.repositorio import FilaJuego, RepositorioPractica, repositorio_practica

router = APIRouter(prefix="/v1", tags=["práctica"])
solo_usuario = requiere_rol("usuario")
JUEGO_VACIO = FilaJuego(racha=0, ultima_practica=None, xp_total=0, xp_semana=0)


def fecha_de_hoy() -> date:
    """Dependencia: la fecha de hoy en Bogotá. En pruebas se reemplaza para fijar el día."""
    return hoy_en_bogota()


def estado_juego(fila: FilaJuego | None, hoy: date) -> EstadoJuego:
    """Sprint 1: meta diaria fija, liga bronce, XP de la tabla `juego` y XP de hoy en 0 (la regla de XP es
    del sprint 2). Sin fila en `juego`, todo en 0."""
    fila = fila or JUEGO_VACIO
    return EstadoJuego(
        racha=racha_visible(fila.racha, fila.ultima_practica, hoy),
        xp_total=fila.xp_total,
        xp_semana=fila.xp_semana,
        meta_diaria=META_DIARIA,
        xp_hoy=0,
        liga=LIGA_INICIAL,
    )


def _estado_de(perfil: Perfil, repo: RepositorioPractica, hoy: date) -> EstadoJuego:
    servidor_id = repo.servidor_de(perfil.id)
    return estado_juego(repo.juego_de(servidor_id) if servidor_id else None, hoy)


@router.get("/yo", response_model=Yo)
def yo(
    perfil: Perfil = Depends(usuario_actual),
    repo: RepositorioPractica = Depends(repositorio_practica),
    hoy: date = Depends(fecha_de_hoy),
) -> Yo:
    """El perfil de quien entra y, si es usuario, su estado del juego (null para un admin)."""
    return Yo(perfil=perfil, juego=_estado_de(perfil, repo, hoy) if perfil.rol == "usuario" else None)


@router.get("/casos/siguiente", response_model=Caso, response_model_exclude_none=True)
def caso_siguiente(
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioPractica = Depends(repositorio_practica),
) -> Caso:
    """Sprint 1, orden fijo: el caso de menor `orden` sin responder; si ya respondió todos, el que respondió
    hace más tiempo. Nunca entrega `respuesta_modelo`."""
    fila = repo.caso_siguiente(repo.servidor_de(perfil.id))
    if fila is None:
        raise ErrorApi("NO_ENCONTRADO", "Todavía no hay casos para practicar.")
    return Caso.model_validate(fila)


@router.post("/respuestas", response_model=RespuestaCreada)
def crear_respuesta(
    entrada: NuevaRespuesta,
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioPractica = Depends(repositorio_practica),
) -> RespuestaCreada:
    """Guarda la respuesta y devuelve la respuesta modelo y la rúbrica para autoevaluarse."""
    respuesta_modelo = repo.respuesta_modelo(entrada.caso_id)
    if respuesta_modelo is None:
        raise ErrorApi("NO_ENCONTRADO", "Ese caso no existe.")
    criterios = repo.rubrica()
    if criterios is None:
        raise ErrorApi("NO_ENCONTRADO", "La rúbrica todavía no está cargada.")
    rubrica = Rubrica.model_validate({"criterios": criterios})
    servidor_id = repo.servidor_de(perfil.id, bloquear=True)
    if servidor_id is None:
        alias = next(iter((perfil.nombre or "").split()), "Servidor")  # como el disparador crear_perfil
        servidor_id = repo.crear_servidor(perfil.id, alias)
    respuesta_id = repo.crear_respuesta(servidor_id, entrada.caso_id, entrada.texto)
    repo.confirmar()
    return RespuestaCreada(respuesta_id=respuesta_id, respuesta_modelo=respuesta_modelo, rubrica=rubrica)


@router.post("/respuestas/{respuesta_id}/autoevaluacion", response_model=EstadoJuego)
def autoevaluar(
    respuesta_id: UUID,
    entrada: Autoevaluacion,
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioPractica = Depends(repositorio_practica),
    hoy: date = Depends(fecha_de_hoy),
    motor: MotorPractica = Depends(motor_practica),
) -> EstadoJuego:
    """Guarda la autoevaluación de una respuesta propia; cuenta como caso completado y actualiza la racha.

    Una respuesta se autoevalúa una vez: si ya tenía autoevaluación, no cambia nada y devuelve el estado
    (así un reintento del front no falla ni suma dos veces)."""
    servidor_id = repo.servidor_de(perfil.id)
    estado = repo.estado_respuesta(respuesta_id, servidor_id) if servidor_id else "no_existe"
    if estado == "no_existe":
        raise ErrorApi("NO_ENCONTRADO", "No encontramos esa respuesta.")
    if estado == "evaluada":
        return estado_juego(repo.juego_de(servidor_id), hoy)
    repo.guardar_autoevaluacion(respuesta_id, entrada.para_guardar())
    motor.autoevaluacion(servidor_id, respuesta_id, entrada.para_guardar())  # BKT del caso (SPEC §7)
    actual = repo.juego_de(servidor_id, bloquear=True) or JUEGO_VACIO
    nuevo = replace(actual, racha=racha_tras_practicar(actual.racha, actual.ultima_practica, hoy), ultima_practica=hoy)
    repo.guardar_racha(servidor_id, nuevo.racha, nuevo.ultima_practica)
    repo.confirmar()
    return estado_juego(nuevo, hoy)


@router.get("/juego", response_model=EstadoJuego)
def juego(
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioPractica = Depends(repositorio_practica),
    hoy: date = Depends(fecha_de_hoy),
) -> EstadoJuego:
    """Racha, XP, meta diaria y liga. Si la última práctica fue anteayer o antes, la racha se muestra en 0."""
    return _estado_de(perfil, repo, hoy)

"""Rutas del hábito (HAC-39, HAC-41 y pausa activa; SPEC §5.1 y §7.1). Solo rol usuario: un admin no practica.

GET /v1/juego (sprint 1) sigue igual; estas rutas lo amplían sin romperlo, y la racha y la XP calculadas también
quedan en la tabla `juego`, así que GET /v1/juego y GET /v1/yo muestran lo mismo.
"""

from datetime import datetime

from fastapi import APIRouter, Depends

from app.auth import requiere_rol
from app.esquemas import Perfil
from app.gamificacion import servicio
from app.gamificacion.esquemas import (
    EncuestaRespuesta,
    EncuestaSalida,
    GamificacionEstado,
    LigaSalida,
    PausaCompletada,
    PreferenciaLiga,
)
from app.gamificacion.repositorio import RepositorioGamificacion, repositorio_gamificacion
from app.gamificacion.servicio import ahora_utc

router = APIRouter(prefix="/v1", tags=["hábito"])
solo_usuario = requiere_rol("usuario")


@router.get("/gamificacion", response_model=GamificacionEstado)
def gamificacion(
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioGamificacion = Depends(repositorio_gamificacion),
    ahora: datetime = Depends(ahora_utc),
) -> GamificacionEstado:
    """XP (total, de la semana y de hoy), nivel, racha, meta diaria (los 3 momentos) y resumen de la liga."""
    return servicio.estado_de(repo, perfil, ahora)


@router.get("/liga", response_model=LigaSalida)
def liga(
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioGamificacion = Depends(repositorio_gamificacion),
    ahora: datetime = Depends(ahora_utc),
) -> LigaSalida:
    """El grupo de la semana: 20 personas de la misma división, con los jugadores sintéticos marcados."""
    return servicio.liga_de(repo, perfil, ahora)


@router.patch("/liga/preferencia", response_model=PreferenciaLiga)
def preferencia_liga(
    entrada: PreferenciaLiga,
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioGamificacion = Depends(repositorio_gamificacion),
    ahora: datetime = Depends(ahora_utc),
) -> PreferenciaLiga:
    """D23: cada persona decide si aparece en la liga. Por defecto aparece con su alias."""
    return servicio.cambiar_preferencia(repo, perfil, entrada, ahora)


@router.post("/pausa", response_model=GamificacionEstado)
def pausa(
    entrada: PausaCompletada,
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioGamificacion = Depends(repositorio_gamificacion),
    ahora: datetime = Depends(ahora_utc),
) -> GamificacionEstado:
    """Pausa activa terminada: deja `juego_completado` con `juego: "pausa_activa"`, sin aciertos. No se califica."""
    return servicio.registrar_pausa(repo, perfil, entrada, ahora)


@router.get("/gamificacion/encuesta", response_model=EncuestaSalida)
def encuesta(
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioGamificacion = Depends(repositorio_gamificacion),
    ahora: datetime = Depends(ahora_utc),
) -> EncuestaSalida:
    """Encuesta de satisfacción laboral (3 ítems de 1 a 5, voluntaria): si toca mostrarla y sus ítems."""
    return servicio.encuesta_de(repo, perfil, ahora)


@router.post("/gamificacion/encuesta", response_model=EncuestaSalida)
def responder_encuesta(
    entrada: EncuestaRespuesta,
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioGamificacion = Depends(repositorio_gamificacion),
    ahora: datetime = Depends(ahora_utc),
) -> EncuestaSalida:
    """Guarda la respuesta o el «ahora no». Solo sale en el panel como variación de grupos de 10 o más."""
    return servicio.responder_encuesta(repo, perfil, entrada, ahora)

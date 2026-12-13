"""Rutas de los juegos sin IA (SPEC, «Juegos sin IA»; contratos `juego_*`): ¿Qué le faltó?, Termómetro, La fila
y el cierre de una lección de Pregunta del Manual.

Solo el rol usuario: un admin, demo o no, recibe SIN_PERMISO porque no practica. El servidor sale del perfil, nunca
de lo que mande el front. La calificación es fija, sin IA (`app/juegos/calificar.py`).
"""

from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query

from app.auth import requiere_rol
from app.db.modelos import DIMENSION_DE_HABILIDAD
from app.errores import ErrorApi
from app.esquemas import Perfil
from app.juegos import servicio
from app.juegos.esquemas import Leccion, RespuestaLaFila, RespuestaQueLeFalto, RespuestaTermometro
from app.juegos.repositorio import RepositorioJuegos, repositorio_juegos
from app.motor.servicio import ahora_utc

router = APIRouter(prefix="/v1/juegos", tags=["juegos"])
solo_usuario = requiere_rol("usuario")
Juego = Literal["que_le_falto", "termometro", "la_fila"]


def _habilidad(habilidad: str | None) -> str | None:
    if habilidad is not None and habilidad not in DIMENSION_DE_HABILIDAD:
        raise ErrorApi("VALIDACION", "Revisa el campo habilidad: no es una de las diez habilidades.")
    return habilidad


@router.get("/{juego}/siguiente")
def siguiente(
    juego: Juego,
    habilidad: str | None = Query(default=None, description="Una de las diez habilidades (SPEC §4)."),
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioJuegos = Depends(repositorio_juegos),
    ahora: datetime = Depends(ahora_utc),
) -> dict[str, Any]:
    """El caso que sigue (contrato `juego_<juego>`), sin la respuesta. Con `?habilidad=`, uno que la entrene si hay.
    No repite un caso en 7 días, salvo la cuenta demo. NO_ENCONTRADO si no queda ninguno por hoy."""
    return servicio.siguiente(repo, perfil, juego, _habilidad(habilidad), ahora)


def _responder(juego: str, item_id: str, entrada: dict[str, Any], perfil: Perfil, repo: RepositorioJuegos,
               ahora: datetime) -> dict[str, Any]:
    resultado = servicio.responder(repo, perfil, juego, item_id, entrada, ahora)
    repo.confirmar()
    return resultado


@router.post("/que_le_falto/{item_id}/respuesta")
def responder_que_le_falto(
    item_id: str,
    entrada: RespuestaQueLeFalto,
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioJuegos = Depends(repositorio_juegos),
    ahora: datetime = Depends(ahora_utc),
) -> dict[str, Any]:
    """Califica lo que marcó la persona (contrato `juego_que_le_falto_resultado`): cada opción alimenta su
    habilidad. Mueve el motor y deja `juego_completado`, salvo si repite el caso en la semana (`repetido`)."""
    return _responder("que_le_falto", item_id, entrada.model_dump(), perfil, repo, ahora)


@router.post("/termometro/{item_id}/respuesta")
def responder_termometro(
    item_id: str,
    entrada: RespuestaTermometro,
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioJuegos = Depends(repositorio_juegos),
    ahora: datetime = Depends(ahora_utc),
) -> dict[str, Any]:
    """Recorre la conversación con las opciones elegidas y califica cada decisión (contrato
    `juego_termometro_resultado`), con la explicación y la cita del Manual de cada una."""
    return _responder("termometro", item_id, entrada.model_dump(), perfil, repo, ahora)


@router.post("/la_fila/{item_id}/respuesta")
def responder_la_fila(
    item_id: str,
    entrada: RespuestaLaFila,
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioJuegos = Depends(repositorio_juegos),
    ahora: datetime = Depends(ahora_utc),
) -> dict[str, Any]:
    """Califica el orden de la fila según la atención prioritaria del Manual (contrato `juego_la_fila_resultado`)."""
    return _responder("la_fila", item_id, entrada.model_dump(), perfil, repo, ahora)


@router.post("/pregunta_manual/leccion")
def cerrar_leccion(
    entrada: Leccion,
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioJuegos = Depends(repositorio_juegos),
    ahora: datetime = Depends(ahora_utc),
) -> dict[str, Any]:
    """Cierra una lección de Pregunta del Manual (contrato `juego_leccion_resultado`): deja `juego_completado` con
    los aciertos a la primera. El motor ya se movió con cada `POST /v1/preguntas/{id}/respuesta`."""
    resultado = servicio.cerrar_leccion(repo, perfil, entrada.preguntas, entrada.momento, ahora)
    repo.confirmar()
    return resultado

"""Los juegos sin IA con la base: qué caso sigue y qué pasa al responder (contratos `juego_*`).

Al terminar un juego: (1) los aciertos por habilidad van a `registrar_aciertos` (solo P(L)); (2) se deja el evento
`juego_completado` con `{juego, momento, aciertos, total, habilidades}`; (3) se guarda la partida en
`juegos_respuestas`. La racha, el XP y la liga (tabla `juego`) no se tocan aquí. Ninguna función confirma: la ruta.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from app.errores import ErrorApi
from app.esquemas import Perfil
from app.juegos.calificar import CALIFICADORES, RespuestaInvalida, vista_publica
from app.juegos.repositorio import RepositorioJuegos
from app.juegos.selector import elegir_item
from app.motor.selector import DIAS_SIN_REPETIR
from app.motor.servicio import registrar_aciertos

EVENTO = "juego_completado"
PREGUNTA_MANUAL = "pregunta_manual"
VENTANA_LECCION = timedelta(hours=6)  # una lección se juega de seguido: sus respuestas son de las últimas horas
SIN_CASOS = "Todavía no hay casos de este juego."
SIN_CASOS_HOY = "Por hoy ya jugaste todos los casos de este juego. Vuelve mañana."


def _servidor(repo: RepositorioJuegos, perfil: Perfil, bloquear: bool = False):
    servidor_id = repo.servidor_de(perfil.id, bloquear=bloquear)
    if servidor_id is None:  # un usuario sin servidor (p. ej. un admin que pasó a usuario), como en el motor
        servidor_id = repo.crear_servidor(perfil.id, next(iter((perfil.nombre or "").split()), "Servidor"))
    return servidor_id


def _avance(por_habilidad: dict[str, list[bool]], cambios: dict[str, tuple[float, float]]) -> list[dict[str, Any]]:
    avance = []
    for h in sorted(por_habilidad):
        antes, despues = cambios.get(h, (None, None))
        avance.append({"id": h, "aciertos": sum(por_habilidad[h]), "total": len(por_habilidad[h]),
                       "p_dominio_antes": antes, "p_dominio_despues": despues})
    return avance


# GET /v1/juegos/{juego}/siguiente ----------------------------------------------------------------


def siguiente(repo: RepositorioJuegos, perfil: Perfil, juego: str, habilidad: str | None, ahora: datetime) -> dict[str, Any]:
    candidatos = repo.candidatos(juego)
    if not candidatos:
        raise ErrorApi("NO_ENCONTRADO", SIN_CASOS)
    servidor_id = repo.servidor_de(perfil.id)
    estados = repo.estados(servidor_id) if servidor_id else {}
    ultima_vez = repo.ultima_vez(servidor_id, juego) if servidor_id else {}
    elegido = elegir_item(candidatos, estados, ultima_vez, ahora, perfil.es_demo, habilidad)
    item = repo.item(juego, elegido) if elegido else None
    if item is None:
        raise ErrorApi("NO_ENCONTRADO", SIN_CASOS_HOY)
    return vista_publica(juego, item)


# POST /v1/juegos/{juego}/{item_id}/respuesta ----------------------------------------------------


def responder(
    repo: RepositorioJuegos, perfil: Perfil, juego: str, item_id: str, entrada: dict[str, Any], ahora: datetime
) -> dict[str, Any]:
    item = repo.item(juego, item_id)
    if item is None:
        raise ErrorApi("NO_ENCONTRADO", "Ese caso no existe o ya no está disponible.")
    try:
        cal = CALIFICADORES[juego](item, entrada)
    except RespuestaInvalida as e:
        raise ErrorApi("VALIDACION", str(e)) from e
    momento = entrada.get("momento")
    servidor_id = _servidor(repo, perfil, bloquear=True)
    ultima = repo.ultima_vez(servidor_id, juego).get(item_id)
    repetido = not perfil.es_demo and ultima is not None and ultima >= ahora - timedelta(days=DIAS_SIN_REPETIR)
    cambios: dict[str, tuple[float, float]] = {}
    if not repetido:
        cambios = registrar_aciertos(repo, servidor_id, cal.por_habilidad, ahora)
        repo.guardar_partida(servidor_id, item_id, juego, momento, dict(entrada), cal.aciertos, cal.total, ahora)
        repo.registrar_evento(perfil.id, EVENTO, {
            "juego": juego, "momento": momento, "aciertos": cal.aciertos, "total": cal.total,
            "habilidades": sorted(cal.por_habilidad), "item_id": item_id,
        }, ahora)
    return {
        "juego": juego, "item_id": item_id, "momento": momento, "aciertos": cal.aciertos, "total": cal.total,
        **cal.detalle, "habilidades": _avance(cal.por_habilidad, cambios), "repetido": repetido,
    }


# POST /v1/juegos/pregunta_manual/leccion ---------------------------------------------------------


def cerrar_leccion(
    repo: RepositorioJuegos, perfil: Perfil, preguntas: list[str], momento: str | None, ahora: datetime
) -> dict[str, Any]:
    """Cierra una lección de Pregunta del Manual. Cada pregunta ya movió el motor al responderla
    (`POST /v1/preguntas/{id}/respuesta`): aquí no se llama `registrar_aciertos` otra vez, solo se deja el evento
    `juego_completado` con los aciertos a la primera. NO_ENCONTRADO si ninguna de esas preguntas tiene respuesta
    guardada en las últimas horas (por ejemplo, si todas eran repetidas de la semana)."""
    servidor_id = repo.servidor_de(perfil.id)
    respuestas = repo.respuestas_de_leccion(servidor_id, preguntas, ahora - VENTANA_LECCION) if servidor_id else []
    if not respuestas:
        raise ErrorApi("NO_ENCONTRADO", "No encontramos respuestas de esta lección.")
    por_habilidad: dict[str, list[bool]] = {}
    for r in respuestas:
        if r.habilidad_id:
            por_habilidad.setdefault(r.habilidad_id, []).append(r.correcta)
    aciertos = sum(r.correcta for r in respuestas)
    repo.registrar_evento(perfil.id, EVENTO, {
        "juego": PREGUNTA_MANUAL, "momento": momento, "aciertos": aciertos, "total": len(respuestas),
        "habilidades": sorted(por_habilidad), "preguntas": [r.pregunta_id for r in respuestas],
    }, ahora)
    return {
        "juego": PREGUNTA_MANUAL, "momento": momento, "aciertos": aciertos, "total": len(respuestas),
        "habilidades": _avance(por_habilidad, {}),
    }

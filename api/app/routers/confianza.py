"""Juegos de confianza y pop-up aleatorio (HAC-28 a HAC-32; SPEC, «Juegos de confianza»; contratos/README.md).

GET  /v1/confianza/estado            usuario -> confianza_estado (antes paga lo que ya esté listo)
POST /v1/confianza/consentimiento    usuario  confianza_consentimiento -> confianza_estado
POST /v1/confianza/decisiones        usuario  confianza_decision -> confianza_decision_guardada
GET  /v1/confianza/resultados        usuario -> confianza_resultados (antes paga lo que ya esté listo)
GET  /v1/confianza/popup             usuario -> confianza_popup (sortea la Z la primera vez)
POST /v1/confianza/popup/visto       usuario -> 204 (evento popup_mostrado)
POST /v1/confianza/popup/respuesta   usuario  confianza_popup_respuesta -> 204 (evento popup_respuesta)
POST /v1/practica/inicio             usuario  confianza_inicio_practica -> 204
POST /v1/interno/confianza/emparejar el cron, con X-Cron-Secreto -> conteo

Solo el rol usuario juega (un admin recibe SIN_PERMISO); la cuenta demo de usuario sí juega. Cada persona ve y
escribe solo lo suyo: su servidor sale de su perfil, nunca de lo que mande el front. Con CONFIANZA_ACTIVA=false las
rutas de los juegos responden NO_DISPONIBLE; el pop-up y los inicios de práctica siguen.
"""

import random
from collections.abc import Callable
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Response

from app.auth import requiere_rol
from app.confianza import servicio
from app.confianza.config import ConfigConfianza, config_confianza
from app.confianza.esquemas import (
    DecisionGuardada,
    EntradaConsentimiento,
    EntradaDecision,
    EntradaInicioPractica,
    EntradaPopupRespuesta,
    EstadoConfianza,
    Popup,
    ResultadosConfianza,
)
from app.confianza.repositorio import RepositorioConfianza, repositorio_confianza
from app.esquemas import Perfil
from app.routers.notificaciones import verificar_cron

router = APIRouter(tags=["confianza"])
solo_usuario = requiere_rol("usuario")


def ahora_confianza() -> datetime:
    """Dependencia: el instante actual, con zona horaria. En pruebas se reemplaza para fijar el reloj."""
    return datetime.now(UTC)


def azar_confianza() -> Callable[[], float]:
    """Dependencia: el sorteo del pop-up (un número entre 0 y 1). En pruebas se reemplaza por uno fijo."""
    return random.SystemRandom().random


def juegos_activos(cfg: ConfigConfianza = Depends(config_confianza)) -> None:
    servicio.exigir_activos(cfg)


@router.get("/v1/confianza/estado", response_model=EstadoConfianza, dependencies=[Depends(juegos_activos)])
def estado(
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioConfianza = Depends(repositorio_confianza),
    ahora: datetime = Depends(ahora_confianza),
) -> EstadoConfianza:
    """Consentimiento, ronda disponible, juegos pendientes y hechos, y fichas ganadas."""
    return servicio.estado(repo, perfil, ahora)


@router.post("/v1/confianza/consentimiento", response_model=EstadoConfianza, dependencies=[Depends(juegos_activos)])
def consentimiento(
    entrada: EntradaConsentimiento,
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioConfianza = Depends(repositorio_confianza),
    ahora: datetime = Depends(ahora_confianza),
) -> EstadoConfianza:
    """Acepta la versión vigente del texto de consentimiento."""
    return servicio.aceptar_consentimiento(repo, perfil, entrada.version, ahora)


@router.post("/v1/confianza/decisiones", response_model=DecisionGuardada, dependencies=[Depends(juegos_activos)])
def decidir(
    entrada: EntradaDecision,
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioConfianza = Depends(repositorio_confianza),
    ahora: datetime = Depends(ahora_confianza),
) -> DecisionGuardada:
    """Guarda la decisión de un juego, validada según su forma. El resultado llega al día siguiente (la demo, ya)."""
    return servicio.decidir(repo, perfil, entrada, ahora)


@router.get("/v1/confianza/resultados", response_model=ResultadosConfianza, dependencies=[Depends(juegos_activos)])
def resultados(
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioConfianza = Depends(repositorio_confianza),
    ahora: datetime = Depends(ahora_confianza),
) -> ResultadosConfianza:
    """Fichas por juego con una explicación corta, y los juegos que esperan su emparejamiento."""
    return servicio.resultados(repo, perfil, ahora)


@router.get("/v1/confianza/popup", response_model=Popup)
def popup(
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioConfianza = Depends(repositorio_confianza),
    cfg: ConfigConfianza = Depends(config_confianza),
    azar: Callable[[], float] = Depends(azar_confianza),
    ahora: datetime = Depends(ahora_confianza),
) -> Popup:
    """Si hoy toca mostrar la invitación a practicar (D17). La primera vez, sortea la Z de la persona."""
    return servicio.popup(repo, perfil, cfg, azar, ahora)


@router.post("/v1/confianza/popup/visto", status_code=204)
def popup_visto(
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioConfianza = Depends(repositorio_confianza),
    ahora: datetime = Depends(ahora_confianza),
) -> Response:
    """El front avisa que mostró la invitación: no vuelve a salir hasta mañana."""
    servicio.popup_visto(repo, perfil, ahora)
    return Response(status_code=204)


@router.post("/v1/confianza/popup/respuesta", status_code=204)
def popup_respuesta(
    entrada: EntradaPopupRespuesta,
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioConfianza = Depends(repositorio_confianza),
    ahora: datetime = Depends(ahora_confianza),
) -> Response:
    """El front avisa qué respondió la persona a la invitación («Sí, vamos» o «Ahora no»)."""
    servicio.popup_respuesta(repo, perfil, entrada.acepto, ahora)
    return Response(status_code=204)


@router.post("/v1/practica/inicio", status_code=204)
def inicio_practica(
    entrada: EntradaInicioPractica,
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioConfianza = Depends(repositorio_confianza),
    ahora: datetime = Depends(ahora_confianza),
) -> Response:
    """Guarda un inicio de práctica con su origen (`popup_random` o `boton_normal`)."""
    servicio.inicio_practica(repo, perfil, entrada.origen, ahora)
    return Response(status_code=204)


@router.post("/v1/interno/confianza/emparejar", dependencies=[Depends(verificar_cron)], include_in_schema=False)
def emparejar(
    repo: RepositorioConfianza = Depends(repositorio_confianza),
    ahora: datetime = Depends(ahora_confianza),
) -> dict[str, int]:
    """El cron paga todas las decisiones listas (sin contrato: solo lo lee el cron)."""
    pagados = servicio.pagar_todo(repo, ahora)
    repo.confirmar()
    return {"resultados": pagados}

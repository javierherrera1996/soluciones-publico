"""Entradas y salidas de las rutas de confianza. Cada modelo sigue su schema `contratos/schemas/confianza_*`."""

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, StrictBool

from app.confianza.juegos import Contraparte, Juego
from app.confianza.rondas import EstadoRonda, Ronda


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")


# Entradas -----------------------------------------------------------------------------------------


class EntradaConsentimiento(_Entrada):
    """confianza_consentimiento: la versión del texto que la persona leyó y aceptó."""

    version: str


class EntradaDecision(_Entrada):
    """confianza_decision: la forma de `decision` depende del juego (SPEC §4); la valida `juegos.validar_decision`."""

    ronda: Ronda
    juego: Juego
    decision: dict[str, Any]


class EntradaInicioPractica(_Entrada):
    """confianza_inicio_practica: por dónde empezó la práctica (D17)."""

    origen: Literal["popup_random", "boton_normal"]


class EntradaPopupRespuesta(_Entrada):
    """confianza_popup_respuesta: qué respondió la persona a la invitación (D17)."""

    acepto: StrictBool


# Salidas ------------------------------------------------------------------------------------------


class PuntoConsentimiento(BaseModel):
    titulo: str
    texto: str


class TextoConsentimiento(BaseModel):
    version: str
    titulo: str
    introduccion: str
    puntos: list[PuntoConsentimiento]
    cuando: str


class Consentimiento(BaseModel):
    aceptado: bool  # aceptó la versión vigente
    version_aceptada: str | None
    texto: TextoConsentimiento


class JuegoDeRonda(BaseModel):
    juego: Juego
    nombre: str
    hecho: bool
    resultado_listo: bool


class RondaConfianza(BaseModel):
    ronda: Ronda
    nombre: str
    estado: EstadoRonda
    abre: date | None
    juegos: list[JuegoDeRonda]


class EstadoConfianza(BaseModel):
    """confianza_estado: GET /v1/confianza/estado."""

    consentimiento: Consentimiento
    ronda_disponible: Ronda | None
    pendientes: list[Juego]  # de la ronda disponible
    hechos: list[Juego]
    rondas: list[RondaConfianza]
    fichas_totales: int
    resultados_listos: int


class ResultadoConfianza(BaseModel):
    """confianza_resultado: lo que pasó en un juego y cuántas fichas ganó."""

    ronda: Ronda
    juego: Juego
    nombre: str
    fichas: int
    contraparte: Contraparte
    explicacion: str
    detalle: dict[str, Any]
    decidido: datetime
    pagado: datetime


class PendienteConfianza(BaseModel):
    ronda: Ronda
    juego: Juego
    nombre: str
    listo_desde: date


class ResultadosConfianza(BaseModel):
    """confianza_resultados: GET /v1/confianza/resultados."""

    resultados: list[ResultadoConfianza]
    pendientes: list[PendienteConfianza]
    fichas_totales: int
    xp_bonus: int


class DecisionGuardada(BaseModel):
    """confianza_decision_guardada: POST /v1/confianza/decisiones. `resultado` llega al instante solo en la demo."""

    ronda: Ronda
    juego: Juego
    decision: dict[str, Any]
    decidido: datetime
    resultado_desde: date
    resultado: ResultadoConfianza | None


class Popup(BaseModel):
    """confianza_popup: GET /v1/confianza/popup."""

    mostrar: bool

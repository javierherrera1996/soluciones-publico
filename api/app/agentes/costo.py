"""Configuración y costo de los juegos con IA (HAC-52): modelos, tiempos, topes de gasto y de uso por persona.

Cada llamada a Claude deja una fila en `uso_ia` con sus tokens y su costo estimado en dólares. Con esa tabla:
- si el gasto del día (en Bogotá) llega a `IA_LIMITE_DIARIO_USD`, la conversación y Tradúcelo responden
  NO_DISPONIBLE con un mensaje amable, hasta el día siguiente;
- cada persona tiene un tope de conversaciones y de frases por día; la cuenta demo, uno más alto.
Sin `ANTHROPIC_API_KEY`, los dos juegos responden NO_DISPONIBLE.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from functools import lru_cache
from typing import Any, Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BOGOTA = timezone(timedelta(hours=-5))  # Colombia no cambia de hora


class ConfigJuegosIA(BaseSettings):
    """Todo entra por variables de entorno (SPEC §3); estos son los valores por defecto."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", protected_namespaces=())

    model_rapido: str = "claude-haiku-5-5"  # MODEL_RAPIDO: el ciudadano simulado
    model_preciso: str = "claude-sonnet-5-5"  # MODEL_PRECISO: el modelo caro (creador de preguntas)
    # Modelo por tarea: el barato por defecto y el caro solo cuando hay duda (PRD, «Arquitectura en Azure»).
    # Para volver al esquema anterior (tres lecturas con Sonnet): MODEL_EVALUADOR=claude-sonnet-5-5 y
    # EVALUADOR_LECTURAS=3.
    model_evaluador: str = "claude-haiku-5-5"  # MODEL_EVALUADOR: la lectura de todos los días
    model_evaluador_escala: str = "claude-sonnet-5-5"  # MODEL_EVALUADOR_ESCALA: solo si hay duda ("" la apaga)
    # EVALUADOR_LECTURAS: 1 es el modo escalonado; con 2 o más, mediana y consenso entre lecturas, sin escalar.
    evaluador_lecturas: int = Field(1, ge=1, le=5)
    # EVALUADOR_MARGEN_ESCALA: se escala si un criterio queda a esta distancia del umbral de acierto (0,7).
    evaluador_margen_escala: float = Field(0.1, ge=0, le=0.5)
    # Por llamada. Con un reintento, el evaluador cabe en unos 45 s, antes de que Vercel corte la función.
    llm_timeout_s: float = Field(20.0, gt=0, le=55)
    ciudadano_esfuerzo: Literal["low", "medium", "high"] = "low"
    evaluador_esfuerzo: Literal["low", "medium", "high"] = "low"
    ciudadano_max_tokens: int = Field(2_000, ge=500, le=8_000)
    evaluador_max_tokens: int = Field(4_000, ge=1_000, le=16_000)
    # Topes. 0 en el gasto apaga los dos juegos; 0 en un tope por persona apaga ese juego para esa persona.
    ia_limite_diario_usd: float = Field(5.0, ge=0)
    ia_conversaciones_por_dia: int = Field(5, ge=0)
    ia_conversaciones_por_dia_demo: int = Field(40, ge=0)
    ia_traducelo_por_dia: int = Field(20, ge=0)
    ia_traducelo_por_dia_demo: int = Field(100, ge=0)


@lru_cache
def config_juegos_ia() -> ConfigJuegosIA:
    return ConfigJuegosIA()


# Dólares por millón de fichas (entrada, salida), tarifa estándar de la API de Anthropic (diciembre de 2026).
# Las lecturas de caché valen 0,1 de la entrada y las escrituras 1,25. Un modelo que no esté aquí (p. ej. el de
# respaldo que elija el servidor) se cobra como el más caro de la lista, para no quedarse corto con el tope.
PRECIOS: dict[str, tuple[float, float]] = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-sonnet-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
    "claude-opus-5": (5.00, 25.00),
    "claude-opus-4-8": (5.00, 25.00),
}
PRECIO_DESCONOCIDO = max(PRECIOS.values())


@dataclass(frozen=True)
class Uso:
    """Lo que gastó una llamada. `tokens_entrada` suma la entrada normal y la de caché."""

    agente: str  # 'ciudadano', 'evaluador' o 'chat'
    modelo: str
    tokens_entrada: int
    tokens_salida: int
    costo_usd: float


def _entero(valor: Any) -> int:
    return valor if isinstance(valor, int) and valor > 0 else 0


def costo_usd(modelo: str, entrada: int, salida: int, cache_leida: int = 0, cache_escrita: int = 0) -> float:
    precio_entrada, precio_salida = PRECIOS.get(modelo, PRECIO_DESCONOCIDO)
    fichas = entrada * precio_entrada + cache_leida * precio_entrada * 0.1 + cache_escrita * precio_entrada * 1.25
    return round((fichas + salida * precio_salida) / 1_000_000, 6)


def uso_de(respuesta: Any, agente: str, modelo_pedido: str) -> Uso:
    """El uso de una respuesta del SDK. Si el servidor respondió con otro modelo (respaldo), se cobra ese."""
    modelo = getattr(respuesta, "model", None) or modelo_pedido
    u = getattr(respuesta, "usage", None)
    entrada = _entero(getattr(u, "input_tokens", 0))
    leida = _entero(getattr(u, "cache_read_input_tokens", 0))
    escrita = _entero(getattr(u, "cache_creation_input_tokens", 0))
    salida = _entero(getattr(u, "output_tokens", 0))
    return Uso(agente, modelo, entrada + leida + escrita, salida, costo_usd(modelo, entrada, salida, leida, escrita))


def inicio_del_dia(ahora: datetime) -> datetime:
    """Medianoche de hoy en Bogotá, en UTC: desde ahí se cuentan el gasto y los topes del día."""
    local = ahora.astimezone(BOGOTA)
    return datetime.combine(local.date(), time(0), tzinfo=BOGOTA).astimezone(timezone.utc)


MENSAJE_SIN_LLAVE = (
    "La práctica con IA no está disponible en este momento. Puedes seguir con los otros juegos mientras tanto."
)
MENSAJE_SIN_CUPO = (
    "Por hoy se acabó el cupo de práctica con IA. Vuelve mañana o sigue con los otros juegos, que no lo usan."
)


def tope_conversaciones(cfg: ConfigJuegosIA, es_demo: bool) -> int:
    return cfg.ia_conversaciones_por_dia_demo if es_demo else cfg.ia_conversaciones_por_dia


def tope_traducelo(cfg: ConfigJuegosIA, es_demo: bool) -> int:
    return cfg.ia_traducelo_por_dia_demo if es_demo else cfg.ia_traducelo_por_dia


def hay_cupo(gastado_hoy_usd: float, cfg: ConfigJuegosIA) -> bool:
    return gastado_hoy_usd < cfg.ia_limite_diario_usd

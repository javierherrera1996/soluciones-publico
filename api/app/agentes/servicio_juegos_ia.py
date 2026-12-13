"""Lo que comparten las rutas de la conversación y de Tradúcelo claro: el cliente de Claude, los topes, la elección
del caso o la frase, y el cierre del juego (motor y evento `juego_completado`)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from functools import lru_cache
from statistics import mean
from typing import Any
from uuid import UUID

import anthropic
from fastapi import Depends

from app.agentes.costo import (
    MENSAJE_SIN_CUPO,
    MENSAJE_SIN_LLAVE,
    ConfigJuegosIA,
    config_juegos_ia,
    hay_cupo,
    inicio_del_dia,
)
from app.agentes.datos_personales import buscar_dato_personal
from app.agentes.esquemas_juegos_ia import CambioHabilidad
from app.agentes.evaluador import ResultadoCriterio, aciertos_por_habilidad
from app.agentes.llamada_ia import ErrorIA
from app.agentes.repositorio_juegos_ia import FilaCaso, FilaFrase, RepositorioJuegosIA
from app.config import Config, config
from app.db.modelos import DIMENSION_DE_HABILIDAD
from app.errores import ErrorApi
from app.esquemas import Perfil
from app.motor.bkt import es_acierto
from app.motor.elo import p_acierto
from app.motor.repositorio import RepositorioMotor
from app.motor.selector import OBJETIVO
from app.motor.servicio import registrar_aciertos

HABILIDADES = tuple(DIMENSION_DE_HABILIDAD)

# Para las habilidades que ningún caso nombra en `habilidades` (solo se permiten las cuatro de la práctica), el
# caso se elige por el protocolo del Manual que cita: poblaciones (III-1) o situaciones especiales (III-2, II-).
PROTOCOLOS_DE_HABILIDAD = {
    "atencion_diferencial": ("III-1.",),
    "protocolos_atencion": ("III-2.", "II-"),
}


@lru_cache(maxsize=1)
def _cliente(llave: str, timeout_s: float) -> anthropic.Anthropic:
    """Un cliente por llave. Sin reintentos del SDK: los hace `llamada_ia` (uno, después de 1 s)."""
    return anthropic.Anthropic(api_key=llave, timeout=timeout_s, max_retries=0)


def cliente_juegos_ia(ajustes: Config = Depends(config), cfg: ConfigJuegosIA = Depends(config_juegos_ia)) -> Any:
    """Dependencia: el cliente de Anthropic, o None sin ANTHROPIC_API_KEY (la ruta responde NO_DISPONIBLE).
    En pruebas se reemplaza por un cliente falso."""
    llave = ajustes.anthropic_api_key.strip()
    return _cliente(llave, cfg.llm_timeout_s) if llave else None


def exigir_cliente(cliente: Any) -> None:
    if cliente is None:
        raise ErrorApi("NO_DISPONIBLE", MENSAJE_SIN_LLAVE)


def exigir_cupo(repo: RepositorioJuegosIA, cfg: ConfigJuegosIA, ahora: datetime) -> None:
    if not hay_cupo(repo.gasto_desde(inicio_del_dia(ahora)), cfg):
        raise ErrorApi("NO_DISPONIBLE", MENSAJE_SIN_CUPO)


def validar_habilidad(habilidad: str | None) -> None:
    if habilidad is not None and habilidad not in HABILIDADES:
        raise ErrorApi("VALIDACION", "Esa habilidad no existe.")


def texto_limpio(texto: str) -> str:
    """Lo que escribió la persona, sin espacios de sobra. Sin texto o con un dato personal, VALIDACION."""
    limpio = texto.strip()
    if not limpio:
        raise ErrorApi("VALIDACION", "Escribe tu mensaje antes de enviarlo.")
    dato = buscar_dato_personal(limpio)
    if dato:
        raise ErrorApi(
            "VALIDACION",
            f"Parece que tu mensaje trae {dato.clase} («{dato.muestra}»). En el juego no escribas datos "
            "personales, ni siquiera inventados: quítalo y vuelve a enviar.",
        )
    return limpio


def servidor_de(repo: RepositorioJuegosIA, perfil: Perfil) -> UUID:
    """El servidor de la persona; si no tiene (p. ej. un admin que pasó a usuario), se crea como en la práctica."""
    servidor_id = repo.servidor_de(perfil.id, bloquear=True)
    if servidor_id is None:
        servidor_id = repo.crear_servidor(perfil.id, next(iter((perfil.nombre or "").split()), "Servidor"))
    return servidor_id


def error_de_ia(repo: RepositorioJuegosIA, perfil: Perfil, juego: str, e: ErrorIA, ahora: datetime) -> ErrorApi:
    """Guarda lo que se gastó aunque la IA haya fallado y convierte el error para la pantalla."""
    repo.registrar_usos(perfil.id, juego, e.usos, ahora)
    repo.confirmar()
    return ErrorApi(e.codigo, e.mensaje)


def _distancia(b: float, theta: float) -> float:
    """Qué tan lejos queda la dificultad de la zona de desafío (p_acierto 0,7), como en el selector del motor."""
    return abs(p_acierto(theta, b) - OBJETIVO)


def elegir_caso(casos: Sequence[FilaCaso], habilidad: str | None, veces: dict[str, int],
                thetas: dict[str, float]) -> FilaCaso:
    """El caso para conversar: de la habilidad pedida si hay; primero los que menos ha jugado la persona, luego el
    de dificultad más cercana a su nivel (Elo), y por último el de menor `orden`."""
    candidatos = list(casos)
    if habilidad:
        de_habilidad = [c for c in casos if habilidad in c.habilidades]
        if not de_habilidad and habilidad in PROTOCOLOS_DE_HABILIDAD:
            prefijos = PROTOCOLOS_DE_HABILIDAD[habilidad]
            de_habilidad = [c for c in casos
                            if any(str(f.get("entrada") or "").startswith(prefijos) for f in c.fuentes)]
        candidatos = de_habilidad or candidatos

    def theta_de(c: FilaCaso) -> float:
        if habilidad and habilidad in thetas:
            return thetas[habilidad]
        return mean([thetas.get(h, 0.0) for h in c.habilidades]) if c.habilidades else 0.0

    return min(candidatos, key=lambda c: (veces.get(c.id, 0), round(_distancia(c.dificultad_b, theta_de(c)), 6),
                                          c.orden, c.id))


def elegir_frase(frases: Sequence[FilaFrase], veces: dict[str, int], thetas: dict[str, float]) -> FilaFrase:
    """La frase de Tradúcelo: la que menos ha jugado la persona, luego la más cercana a su nivel, luego `orden`."""
    def theta_de(f: FilaFrase) -> float:
        return mean([thetas.get(h, 0.0) for h in f.habilidades]) if f.habilidades else 0.0

    return min(frases, key=lambda f: (veces.get(f.id, 0), round(_distancia(f.dificultad_b, theta_de(f)), 6),
                                      f.orden, f.id))


def cerrar_juego(
    motor: RepositorioMotor,
    perfil: Perfil,
    servidor_id: UUID,
    juego: str,
    momento: str | None,
    resultado: Sequence[ResultadoCriterio],
    criterios_de: dict[str, list[str]],
    ahora: datetime,
    mover_motor: bool = True,
) -> tuple[int, int, list[CambioHabilidad]]:
    """Las dos cosas que hace la API al terminar un juego (brief común): 1) `registrar_aciertos` con un acierto
    o fallo por cada criterio no incierto de cada habilidad; 2) el evento `juego_completado`. No confirma.
    Devuelve (aciertos, total, cambios de P(L) por habilidad)."""
    cambios: dict[str, tuple[float, float]] = {}
    if mover_motor:
        cambios = registrar_aciertos(motor, servidor_id, aciertos_por_habilidad(resultado, criterios_de), ahora)
    contados = [r for r in resultado if not r.incierto]
    aciertos = sum(1 for r in contados if es_acierto(r.puntaje))
    total = len(contados)
    motor.registrar_evento(
        perfil.id,
        "juego_completado",
        {"juego": juego, "momento": momento, "aciertos": aciertos, "total": total,
         "habilidades": sorted(criterios_de)},
        ahora,
    )
    return aciertos, total, [CambioHabilidad(id=h, antes=a, despues=d) for h, (a, d) in sorted(cambios.items())]

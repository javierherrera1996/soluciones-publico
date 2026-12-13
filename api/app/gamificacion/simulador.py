"""Simulador de aprendices (HAC-43, SPEC §8.4 y PRD «Cómo se evalúa el motor»).

Servidores sintéticos con un **dominio real oculto** por habilidad responden retos durante varias sesiones. Cada
uno juega dos veces, con los mismos números al azar: una con el **motor adaptativo** (`app.motor.selector.elegir`,
el mismo de GET /v1/preguntas/siguiente, con sus reglas: sin repetir en 7 días, una habilidad nueva por día y
repasos) y otra con un **orden fijo** de retos (de los más fáciles a los más difíciles, alternando habilidades).
Se compara cuántas sesiones tarda cada uno en dominar todo y cuánto se equivoca el BKT frente al dominio real.

Cómo responde un aprendiz (modelo de BKT con parámetros propios de cada persona, distintos de los del motor):

- Cada habilidad empieza sabida o no (más probable si su perfil es «con experiencia»).
- Si la sabe, acierta salvo descuido (`S` propio, 5 a 15 %); si no, acierta adivinando (`G` propio, 15 a 25 %).
- Después de cada intento puede aprender la habilidad (probabilidad `T` propia, 8 a 25 %) y no la olvida.

Sin modelo de lenguaje: en la hackathon cada aprendiz responde según su dominio real (SPEC §8.4).
Usa las funciones de `app/motor/` sin modificarlas: `elegir`, `tras_observar` y `actualizar_elo`.
"""

import math
import random
import statistics
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from app.motor.bkt import UMBRAL_DOMINIO
from app.motor.config import DIAS_REPASO, HABILIDADES_NUEVAS_POR_DIA
from app.motor.elo import actualizar_elo
from app.motor.selector import Candidata, EstadoHabilidad, Historial, elegir
from app.motor.servicio import tras_observar

Estrategia = Literal["adaptativo", "orden_fijo"]
ESTRATEGIAS: tuple[Estrategia, ...] = ("adaptativo", "orden_fijo")
NOMBRES: dict[Estrategia, str] = {"adaptativo": "Motor adaptativo", "orden_fijo": "Orden fijo"}

HABILIDADES = (
    "protocolos_atencion", "atencion_diferencial", "gestion_peticiones", "lenguaje_claro",
    "empatia", "manejo_conflicto", "autocuidado",
    "orientacion_ciudadania", "trabajo_equipo", "adaptacion_aprendizaje",
)
INICIO = datetime(2027, 1, 11, 13, 0, tzinfo=UTC)  # un lunes a las 8:00 a. m. de Bogotá


@dataclass(frozen=True)
class ConfigSimulacion:
    aprendices: int = 200
    sesiones: int = 40
    retos_por_sesion: int = 5  # la sesión diaria de unos 5 minutos
    retos_por_habilidad: int = 24
    habilidades: tuple[str, ...] = HABILIDADES
    semilla: int = 2026


@dataclass
class Aprendiz:
    """Un servidor sintético. `sabe` es su dominio real: el motor nunca lo ve."""

    clave: str
    perfil: str
    sabe: dict[str, bool]
    aprende: float
    adivina: float
    descuido: float


def crear_aprendices(cfg: ConfigSimulacion) -> list[Aprendiz]:
    rng = random.Random(cfg.semilla)
    aprendices = []
    for i in range(cfg.aprendices):
        perfil = rng.choice(("nuevo", "intermedio", "con_experiencia"))
        p_sabe = {"nuevo": 0.1, "intermedio": 0.3, "con_experiencia": 0.55}[perfil]
        aprendices.append(
            Aprendiz(
                clave=f"sintetico-{i:03d}",
                perfil=perfil,
                sabe={h: rng.random() < p_sabe for h in cfg.habilidades},
                aprende=rng.uniform(0.08, 0.25),
                adivina=rng.uniform(0.15, 0.25),
                descuido=rng.uniform(0.05, 0.15),
            )
        )
    return aprendices


def crear_banco(cfg: ConfigSimulacion) -> list[Candidata]:
    """Retos sintéticos: `retos_por_habilidad` por habilidad, con dificultades de −1 a 1."""
    rng = random.Random(cfg.semilla + 1)
    banco = []
    for h in cfg.habilidades:
        for j in range(cfg.retos_por_habilidad):
            banco.append(Candidata(f"{h}-{j:02d}", h, round(rng.uniform(-1.0, 1.0), 2)))
    return banco


def orden_fijo(banco: list[Candidata], habilidades: tuple[str, ...]) -> list[Candidata]:
    """El orden fijo: de los más fáciles a los más difíciles, alternando habilidades (como el `orden` del sprint 1)."""
    por_habilidad = {h: sorted((c for c in banco if c.habilidad_id == h), key=lambda c: (c.dificultad_b, c.id))
                     for h in habilidades}
    salida = []
    for i in range(max(len(v) for v in por_habilidad.values())):
        for h in habilidades:
            if i < len(por_habilidad[h]):
                salida.append(por_habilidad[h][i])
    return salida


@dataclass
class Corrida:
    """Lo que pasó con un aprendiz en una estrategia, sesión por sesión."""

    # Una entrada por sesión, desde la 0 (antes de practicar).
    dominio_real: list[float] = field(default_factory=list)  # fracción de habilidades que de verdad sabe
    dominio_estimado: list[float] = field(default_factory=list)  # P(L) promedio del BKT
    error_bkt: list[float] = field(default_factory=list)  # |P(L) − real| promedio
    sesion_dominio: int | None = None  # primera sesión al final de la cual sabe todas (0: ya las sabía)


def _historial(ultima_pregunta: dict, ultima_habilidad: dict, primera_habilidad: dict) -> Historial:
    return Historial(dict(ultima_pregunta), dict(ultima_habilidad), dict(primera_habilidad))


def simular_aprendiz(
    aprendiz: Aprendiz, banco: list[Candidata], fijo: list[Candidata], cfg: ConfigSimulacion, estrategia: Estrategia
) -> Corrida:
    """Las `cfg.sesiones` sesiones de un aprendiz con una estrategia. Los números al azar dependen solo del aprendiz,
    así que las dos estrategias enfrentan la misma suerte."""
    rng = random.Random(f"{cfg.semilla}:{aprendiz.clave}")
    sabe = dict(aprendiz.sabe)
    estados: dict[str, EstadoHabilidad] = {}
    dificultad = {c.id: c.dificultad_b for c in banco}
    habilidad_de = {c.id: c.habilidad_id for c in banco}
    ultima_pregunta: dict[str, datetime] = {}
    ultima_habilidad: dict[str, datetime] = {}
    primera_habilidad: dict[str, datetime] = {}
    puntero = 0
    corrida = Corrida()

    def medir(sesion: int) -> None:
        reales = [1.0 if sabe[h] else 0.0 for h in cfg.habilidades]
        estimados = [estados.get(h, EstadoHabilidad()).p_dominio for h in cfg.habilidades]
        corrida.dominio_real.append(statistics.fmean(reales))
        corrida.dominio_estimado.append(statistics.fmean(estimados))
        corrida.error_bkt.append(statistics.fmean(abs(e - r) for e, r in zip(estimados, reales, strict=True)))
        if corrida.sesion_dominio is None and all(reales):
            corrida.sesion_dominio = sesion

    medir(0)  # antes de practicar
    for sesion in range(1, cfg.sesiones + 1):
        ahora = INICIO + timedelta(days=sesion - 1)
        for _ in range(cfg.retos_por_sesion):
            if estrategia == "adaptativo":
                candidatas = [Candidata(c.id, c.habilidad_id, dificultad[c.id]) for c in banco]
                historial = _historial(ultima_pregunta, ultima_habilidad, primera_habilidad)
                eleccion = elegir(candidatas, estados, historial, ahora, DIAS_REPASO, HABILIDADES_NUEVAS_POR_DIA)
                if eleccion is None:
                    break  # el motor no tiene nada que cumpla sus reglas: la sesión termina antes
                reto = eleccion.pregunta_id
            else:
                reto = fijo[puntero % len(fijo)].id
                puntero += 1
            h = habilidad_de[reto]
            sabia = sabe[h]
            acierto = rng.random() >= aprendiz.descuido if sabia else rng.random() < aprendiz.adivina
            if not sabia and rng.random() < aprendiz.aprende:
                sabe[h] = True  # aprende con la práctica y no olvida
            antes = estados.get(h, EstadoHabilidad())
            despues = tras_observar(antes, [acierto], ahora)
            theta, b = actualizar_elo(antes.theta, dificultad[reto], acierto)
            estados[h] = EstadoHabilidad(despues.p_dominio, theta, despues.intentos, despues.dominada_en)
            dificultad[reto] = b
            ultima_pregunta[reto] = ahora
            ultima_habilidad[h] = ahora
            primera_habilidad.setdefault(h, ahora)
            ahora += timedelta(minutes=1)
        medir(sesion)
    return corrida


def _redondear(x: float, n: int = 3) -> float:
    return round(x, n)


def resumir(corridas: list[Corrida], cfg: ConfigSimulacion) -> dict[str, Any]:
    """Curvas promedio por sesión y sesiones hasta dominar (mediana y promedio entre quienes lo lograron)."""
    curva = []
    for i in range(cfg.sesiones + 1):
        curva.append({
            "sesion": i,
            "dominio_real": _redondear(statistics.fmean(c.dominio_real[i] for c in corridas)),
            "dominio_estimado": _redondear(statistics.fmean(c.dominio_estimado[i] for c in corridas)),
            "error_bkt": _redondear(statistics.fmean(c.error_bkt[i] for c in corridas)),
        })
    lograron = [c.sesion_dominio for c in corridas if c.sesion_dominio is not None]
    # Mediana de todos: quien no lo logró cuenta como «más de `sesiones`»; si son más de la mitad, no hay mediana.
    mediana = statistics.median_low([math.inf if c.sesion_dominio is None else c.sesion_dominio for c in corridas])
    return {
        "sesiones_hasta_dominar": {
            "mediana": None if math.isinf(mediana) else mediana,
            "promedio": _redondear(statistics.fmean(lograron), 1) if lograron else None,
            "dominaron_pct": _redondear(100 * len(lograron) / len(corridas), 1),
        },
        "error_bkt_final": curva[-1]["error_bkt"],
        "curva": curva,
    }


def simular(cfg: ConfigSimulacion = ConfigSimulacion(), avance: Callable[[int, int], None] | None = None) -> dict[str, Any]:
    """Corre las dos estrategias con los mismos aprendices y devuelve el resultado (formato `aprendizaje_simulacion`)."""
    aprendices = crear_aprendices(cfg)
    banco = crear_banco(cfg)
    fijo = orden_fijo(banco, cfg.habilidades)
    corridas: dict[Estrategia, list[Corrida]] = {e: [] for e in ESTRATEGIAS}
    for i, aprendiz in enumerate(aprendices, start=1):
        for e in ESTRATEGIAS:
            corridas[e].append(simular_aprendiz(aprendiz, banco, fijo, cfg, e))
        if avance:
            avance(i, len(aprendices))
    estrategias = {e: {"nombre": NOMBRES[e], **resumir(corridas[e], cfg)} for e in ESTRATEGIAS}
    a = estrategias["adaptativo"]["sesiones_hasta_dominar"]["mediana"]
    f = estrategias["orden_fijo"]["sesiones_hasta_dominar"]["mediana"]
    return {
        "parametros": {
            "aprendices": cfg.aprendices,
            "sesiones": cfg.sesiones,
            "retos_por_sesion": cfg.retos_por_sesion,
            "habilidades": len(cfg.habilidades),
            "retos_por_habilidad": cfg.retos_por_habilidad,
            "semilla": cfg.semilla,
        },
        "umbral": UMBRAL_DOMINIO,
        "estrategias": estrategias,
        "conclusion": _conclusion(a, f, len(cfg.habilidades)),
        "sintetico": True,
    }


def _conclusion(adaptativo: float | None, fijo: float | None, habilidades: int) -> str:
    if adaptativo is not None and fijo is None:
        return (f"Con el motor adaptativo, la mitad de los aprendices domina las {habilidades} habilidades en "
                f"{adaptativo:g} sesiones o menos; con el orden fijo, la mitad no lo logra en las sesiones simuladas.")
    if adaptativo is None or fijo is None:
        return "Con estas sesiones, la mitad de los aprendices no alcanza a dominar todas las habilidades."
    if adaptativo < fijo:
        return (f"Con el motor adaptativo, la mitad de los aprendices domina las {habilidades} habilidades en "
                f"{adaptativo:g} sesiones o menos; con el orden fijo, en {fijo:g}.")
    return f"El motor adaptativo no fue más rápido que el orden fijo en esta simulación ({adaptativo:g} contra {fijo:g} sesiones)."

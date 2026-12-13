"""Dificultad tipo Elo (SPEC §8.2): habilidad de la persona (`theta`) frente a dificultad del reto (`b`).

Funciones puras. `theta` vive en `dominio.theta` (por persona y habilidad) y `b` en `preguntas.dificultad_b`
o `casos.dificultad_b`.
"""

import math

K = 0.3  # cuánto se mueven theta y b en cada intento


def p_acierto(theta: float, b: float) -> float:
    """Probabilidad de acertar: 1 / (1 + e^-(theta - b)). Escrita para no desbordarse con diferencias grandes."""
    x = theta - b
    if x >= 0:
        return 1 / (1 + math.exp(-x))
    z = math.exp(x)
    return z / (1 + z)


def actualizar_elo(theta: float, b: float, acierto: bool, K: float = K) -> tuple[float, float]:
    """(theta, b) después de un intento: si acierta, la persona sube y el reto baja; si falla, al revés."""
    p = p_acierto(theta, b)
    y = 1.0 if acierto else 0.0
    return theta + K * (y - p), b - K * (y - p)

"""BKT por habilidad (SPEC §8.1): la probabilidad de que la persona ya domine una habilidad.

Funciones puras, sin base ni reloj. Un acierto es elegir la correcta en una pregunta o sacar 0,7 o más en un
criterio de la rúbrica (SPEC §7).
"""

from typing import Literal

P_L0 = 0.30  # dominio inicial
T = 0.15  # probabilidad de aprender en cada intento
G = 0.20  # probabilidad de acertar sin saber (adivinar)
S = 0.10  # probabilidad de fallar sabiendo (descuido)

UMBRAL_EN_CAMINO = 0.60
UMBRAL_DOMINIO = 0.95
UMBRAL_ACIERTO = 0.7  # puntaje de un criterio que cuenta como acierto (SPEC §7)

# Al guardar: 4 decimales (la columna es real) y nunca 1 exacto, porque con P(L) = 1 un fallo ya no lo baja.
DECIMALES = 4
P_MAXIMA = 0.9999

Nivel = Literal["aprendiendo", "en_camino", "dominada"]


def actualizar_bkt(p: float, acierto: bool, incierto: bool = False, T: float = T, G: float = G, S: float = S) -> float:
    """P(L) después de un intento. Con `incierto`, la evidencia mueve la mitad (SPEC §8.1)."""
    if acierto:
        post = p * (1 - S) / (p * (1 - S) + (1 - p) * G)
    else:
        post = p * S / (p * S + (1 - p) * (1 - G))
    if incierto:  # mitad del efecto
        post = (p + post) / 2
    return post + (1 - post) * T


def es_acierto(puntaje: float) -> bool:
    """Un puntaje de criterio de 0,7 o más cuenta como acierto para el motor (SPEC §7)."""
    return puntaje >= UMBRAL_ACIERTO


def para_guardar(p: float) -> float:
    """P(L) como se guarda y se muestra: 4 decimales y como máximo 0,9999."""
    return min(round(p, DECIMALES), P_MAXIMA)


def dominada(p: float) -> bool:
    return p >= UMBRAL_DOMINIO


def nivel(p: float) -> Nivel:
    """aprendiendo: menos de 0,60. en_camino: de 0,60 a menos de 0,95. dominada: 0,95 o más (SPEC §8.1)."""
    if dominada(p):
        return "dominada"
    return "en_camino" if p >= UMBRAL_EN_CAMINO else "aprendiendo"

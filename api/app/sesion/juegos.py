"""Catálogo de juegos de la sesión diaria: el eje «cómo se juega» (SPEC §4, «Dos ejes»).

Cada juego tiene un tipo (rápido, decidir o producir), una pantalla (`ruta`, contrato común de rutas) y las
habilidades que puede entrenar (el eje «qué entrena»). La pregunta del Manual entrena las diez, porque el banco
tiene preguntas de todas. Pausa activa no se califica y la medición (dictador, ultimátum, confianza, bienes
públicos) queda fuera del motor: ninguna de las dos es un brazo de LinUCB.

El plan puede proponer un juego que todavía no tiene pantalla: la ruta ya está acordada con quien lo construye.
"""

from dataclasses import dataclass
from typing import Literal

from app.db.modelos import DIMENSION_DE_HABILIDAD, JUEGOS_SESION, MOMENTOS_SESION

Momento = Literal["calentamiento", "reto", "bonus"]
TipoJuego = Literal["rapido", "decidir", "producir"]

MOMENTOS: tuple[Momento, ...] = MOMENTOS_SESION  # type: ignore[assignment]
TODAS = frozenset(DIMENSION_DE_HABILIDAD)


@dataclass(frozen=True)
class Juego:
    id: str
    tipo: TipoJuego
    ruta: str
    habilidades: frozenset[str]
    preguntas: int = 1  # cuántas rondas o preguntas cuentan como hecho


JUEGOS: dict[str, Juego] = {
    j.id: j
    for j in (
        Juego("pregunta_manual", "rapido", "/jugar/pregunta", TODAS, preguntas=3),
        Juego(
            "que_le_falto",
            "rapido",
            "/jugar/que-le-falto",
            frozenset({"empatia", "lenguaje_claro", "manejo_conflicto", "gestion_peticiones", "protocolos_atencion"}),
        ),
        Juego("la_fila", "rapido", "/jugar/la-fila", frozenset({"atencion_diferencial", "protocolos_atencion"})),
        Juego(
            "termometro",
            "decidir",
            "/jugar/termometro",
            frozenset({"empatia", "manejo_conflicto", "lenguaje_claro", "gestion_peticiones"}),
        ),
        Juego(
            "conversacion",
            "producir",
            "/jugar/conversacion",
            frozenset(
                {
                    "empatia", "manejo_conflicto", "lenguaje_claro", "gestion_peticiones",
                    "atencion_diferencial", "protocolos_atencion", "orientacion_ciudadania",
                }
            ),
        ),
        Juego("traducelo_claro", "producir", "/jugar/traducelo", frozenset({"lenguaje_claro", "gestion_peticiones"})),
    )
}
assert tuple(JUEGOS) == JUEGOS_SESION  # el mismo orden y los mismos que la regla de la migración 0009

# Los brazos de LinUCB en cada momento, en orden de preferencia para los empates.
BRAZOS: dict[str, tuple[str, ...]] = {
    "calentamiento": ("pregunta_manual", "que_le_falto", "la_fila"),
    "reto": ("termometro", "conversacion", "traducelo_claro"),
    "bonus": ("pregunta_manual", "que_le_falto", "la_fila"),
}

# En el calentamiento lo usual es la pregunta del Manual; los otros rápidos salen de vez en cuando, cuando LinUCB
# los ve mucho mejores (o todavía no los conoce bien).
VENTAJA_CALENTAMIENTO = {"pregunta_manual": 0.35}

RUTA_PAUSA = "/pausa"


def ruta(juego: str, habilidad: str, momento: str) -> str:
    """La pantalla del juego con `?habilidad=&momento=` (contrato común de rutas)."""
    return f"{JUEGOS[juego].ruta}?habilidad={habilidad}&momento={momento}"

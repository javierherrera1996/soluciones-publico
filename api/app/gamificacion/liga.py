"""Liga semanal (HAC-41): funciones puras, sin base. La semana va de lunes a domingo en hora de Bogotá.

- **Divisiones:** bronce, plata, oro y diamante. Quien entra por primera vez empieza en bronce.
- **Grupos de 20 por semana:** quien entra a la liga esa semana ocupa el primer grupo de su división con lugar.
  Las personas reales se guardan en `liga_semanal`; lo que falte para llegar a 20 se llena con jugadores
  sintéticos («jugador de ejemplo»), si los hay (`servidores.sintetico`, demo).
- **Ascenso y descenso** al cerrar la semana: con un grupo de n personas, k = ⌈n / 4⌉ (5 en un grupo de 20).
  Suben los k primeros con XP (salvo en diamante). Bajan los k últimos si el grupo tiene 8 o más (salvo en
  bronce). Los demás se quedan. Empates: más XP primero, luego alias e id.
- **Jugadores sintéticos:** no tienen eventos. Su división y su XP de cada semana se derivan de su id (siempre el
  mismo resultado para el mismo id, semana e instante) y su XP crece a lo largo de la semana. Se marcan siempre.
- **Ranking opcional (D23):** quien decide no aparecer no está en ningún grupo y no ve el de los demás.
"""

import hashlib
import math
import random
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Literal

from app.gamificacion.reglas import inicio_del_dia

Division = Literal["bronce", "plata", "oro", "diamante"]
DIVISIONES: tuple[Division, ...] = ("bronce", "plata", "oro", "diamante")
Resultado = Literal["sube", "baja", "se_queda"]
Zona = Literal["sube", "baja", "se_queda"]

TAMANO_GRUPO = 20
MINIMO_PARA_BAJAR = 8
# XP por día activo de un jugador sintético: (mínimo, máximo) en bronce; las divisiones de arriba multiplican.
XP_DIA_SINTETICO = (5, 25)
ESCALA_DIVISION: dict[Division, float] = {"bronce": 1.0, "plata": 1.5, "oro": 2.0, "diamante": 2.6}


def _hash(*partes: object) -> int:
    texto = ":".join(str(p) for p in partes)
    return int.from_bytes(hashlib.sha256(texto.encode()).digest()[:8], "big")


def division_tras(division: Division, resultado: Resultado | None) -> Division:
    """La división de la semana siguiente."""
    i = DIVISIONES.index(division)
    if resultado == "sube":
        i = min(i + 1, len(DIVISIONES) - 1)
    elif resultado == "baja":
        i = max(i - 1, 0)
    return DIVISIONES[i]


# Jugadores sintéticos -------------------------------------------------------------------------------


def division_sintetica(clave: str, semana: date) -> Division:
    """Un jugador sintético cambia de división cada semana, repartidos por igual entre las cuatro."""
    return DIVISIONES[_hash("division", clave, semana) % len(DIVISIONES)]


def xp_sintetica(clave: str, semana: date, division: Division, ahora: datetime) -> int:
    """XP de liga de un jugador sintético en esa semana hasta `ahora`: practica algunos días (según su constancia)
    y el día en curso cuenta en proporción a lo que va del día."""
    rng = random.Random(_hash("xp", clave, semana))
    constancia = rng.random()
    escala = ESCALA_DIVISION[division]
    por_dia = [
        (rng.randint(*XP_DIA_SINTETICO) * escala if rng.random() < constancia else 0.0) for _ in range(7)
    ]
    transcurrido = (ahora - inicio_del_dia(semana)) / timedelta(days=1)
    transcurrido = min(max(transcurrido, 0.0), 7.0)
    completos = int(transcurrido)
    xp = sum(por_dia[:completos])
    if completos < 7:
        xp += por_dia[completos] * (transcurrido - completos)
    return int(round(xp))


@dataclass(frozen=True)
class Sintetico:
    clave: str  # id del servidor
    alias: str


def relleno(
    sinteticos: Sequence[Sintetico], semana: date, division: Division, grupo: int, lugares: int
) -> list[Sintetico]:
    """Los jugadores sintéticos que completan un grupo: los de esa división esa semana, en un orden fijo por semana;
    el grupo g toma su tramo. Si no alcanzan, menos (nunca repite a alguien en el mismo grupo)."""
    if lugares <= 0:
        return []
    de_division = sorted(
        (s for s in sinteticos if division_sintetica(s.clave, semana) == division),
        key=lambda s: (_hash("orden", s.clave, semana), s.clave),
    )
    if not de_division:
        return []
    lugares = min(lugares, len(de_division))
    inicio = (grupo * TAMANO_GRUPO) % len(de_division)
    return [de_division[(inicio + i) % len(de_division)] for i in range(lugares)]


# Tabla del grupo --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Participante:
    clave: str  # id del servidor
    alias: str
    xp_semana: int
    sintetico: bool


@dataclass(frozen=True)
class Puesto:
    participante: Participante
    posicion: int
    zona: Zona


def cupos(n: int) -> int:
    """Cuántos suben (y cuántos bajan) en un grupo de n: ⌈n / 4⌉, 5 en un grupo de 20."""
    return math.ceil(n / 4) if n > 0 else 0


def tabla(participantes: Sequence[Participante], division: Division) -> list[Puesto]:
    """El grupo ordenado, con la posición y la zona de cada quien (la zona es lo que pasaría si la semana cerrara
    ahora). Más XP primero; empates por alias e id."""
    orden = sorted(participantes, key=lambda p: (-p.xp_semana, p.alias.casefold(), p.clave))
    n, k = len(orden), cupos(len(orden))
    puestos = []
    for i, p in enumerate(orden, start=1):
        zona: Zona = "se_queda"
        if i <= k and p.xp_semana > 0 and division != DIVISIONES[-1]:
            zona = "sube"
        elif i > n - k and n >= MINIMO_PARA_BAJAR and division != DIVISIONES[0]:
            zona = "baja"
        puestos.append(Puesto(p, i, zona))
    return puestos

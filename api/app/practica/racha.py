"""Racha (SPEC §7): funciones puras, sin base ni reloj. El día se cuenta en hora de Bogotá.

- Practicar hoy otra vez no cambia la racha.
- Practicar el día siguiente a `ultima_practica` suma 1.
- Si nunca practicó, o la última vez fue anteayer o antes, la racha queda en 1.
- Al leer el juego, una racha cuya última práctica fue anteayer o antes se muestra en 0 (sin escribirla).
"""

from datetime import UTC, date, datetime, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

UN_DIA = timedelta(days=1)


def _zona_bogota() -> tzinfo:
    """America/Bogota. Si el entorno no trae la base de zonas horarias (algunos runtimes sin servidor),
    UTC-5 fijo: Colombia no tiene horario de verano desde 1993."""
    try:
        return ZoneInfo("America/Bogota")
    except ZoneInfoNotFoundError:
        return timezone(timedelta(hours=-5), "America/Bogota")


ZONA_BOGOTA = _zona_bogota()


def hoy_en_bogota(ahora: datetime | None = None) -> date:
    """La fecha en Bogotá para el instante dado (por defecto, ahora). El instante debe traer zona horaria."""
    ahora = datetime.now(UTC) if ahora is None else ahora
    if ahora.tzinfo is None:
        raise ValueError("El instante debe traer zona horaria.")
    return ahora.astimezone(ZONA_BOGOTA).date()


def racha_tras_practicar(racha: int, ultima_practica: date | None, hoy: date) -> int:
    """La racha después de completar un caso hoy. La nueva `ultima_practica` es `hoy`.

    Una `ultima_practica` futura (relojes distintos) cuenta como hoy, para no sumar dos veces."""
    if ultima_practica is not None and ultima_practica >= hoy:
        return max(racha, 1)
    if ultima_practica == hoy - UN_DIA:
        return racha + 1
    return 1


def racha_visible(racha: int, ultima_practica: date | None, hoy: date) -> int:
    """La racha que se muestra hoy: 0 si la última práctica fue anteayer o antes; si no, la guardada."""
    if ultima_practica is not None and ultima_practica < hoy - UN_DIA:
        return 0
    return racha

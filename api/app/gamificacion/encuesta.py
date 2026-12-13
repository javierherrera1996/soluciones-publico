"""Encuesta corta de satisfacción laboral del servidor (indicador oficial «Satisfacción laboral, antes y después»).

Tres ítems de 1 a 5, voluntaria: cada ítem se puede saltar y toda la encuesta se puede dejar para después («ahora
no»). Sale al terminar la primera sesión (el primer día con práctica) y luego cada 4 semanas, contadas desde la
última vez que se mostró y se respondió o se dejó para después. El panel solo muestra la variación entre la primera
respuesta y la última, en grupos de 10 o más. Nunca sirve para evaluar el desempeño de nadie.
"""

import statistics
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Literal

from app.practica.racha import hoy_en_bogota

ITEMS = (
    ("preparado", "Me siento preparado/a para atender casos difíciles"),
    ("valorado", "Siento que mi trabajo de atención a la ciudadanía es valorado"),
    ("satisfecho", "En general, estoy satisfecho/a con mi trabajo"),
)
ESCALA = (1, 5)
DIAS_ENTRE_ENCUESTAS = 28

Motivo = Literal["primera", "seguimiento"]


@dataclass(frozen=True)
class RespuestaEncuesta:
    creado: datetime
    preparado: int | None = None
    valorado: int | None = None
    satisfecho: int | None = None
    omitida: bool = False

    @property
    def valores(self) -> list[int]:
        return [v for v in (self.preparado, self.valorado, self.satisfecho) if v is not None]

    @property
    def respondida(self) -> bool:
        return not self.omitida and bool(self.valores)

    @property
    def promedio(self) -> float | None:
        return statistics.fmean(self.valores) if self.respondida else None


@dataclass(frozen=True)
class EstadoEncuesta:
    pendiente: bool
    motivo: Motivo | None
    ultima: date | None
    proxima: date | None


def estado_encuesta(respuestas: Iterable[RespuestaEncuesta], practico: bool, hoy: date) -> EstadoEncuesta:
    """Pendiente si ya practicó y nunca la vio, o si la última vez (respondida u omitida) fue hace 4 semanas o más."""
    ultima = max((hoy_en_bogota(r.creado) for r in respuestas), default=None)
    if not practico:
        return EstadoEncuesta(False, None, ultima, None)
    if ultima is None:
        return EstadoEncuesta(True, "primera", None, hoy)
    proxima = ultima + timedelta(days=DIAS_ENTRE_ENCUESTAS)
    return EstadoEncuesta(hoy >= proxima, "seguimiento" if hoy >= proxima else None, ultima, proxima)


def antes_y_despues(respuestas: Sequence[RespuestaEncuesta]) -> tuple[float, float] | None:
    """Promedio de la primera respuesta y de la última (de días distintos). None si no hay las dos."""
    hechas = sorted((r for r in respuestas if r.respondida), key=lambda r: r.creado)
    if len(hechas) < 2 or hoy_en_bogota(hechas[-1].creado) == hoy_en_bogota(hechas[0].creado):
        return None
    return hechas[0].promedio, hechas[-1].promedio  # type: ignore[return-value]

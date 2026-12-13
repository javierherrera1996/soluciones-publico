"""LinUCB disjunto (Li et al., 2010), en Python puro: un brazo por juego dentro de cada momento (SPEC §8.6).

Cada brazo guarda A⁻¹ (d × d) y b (d). Con un contexto x, el puntaje es θᵀx + α·√(xᵀA⁻¹x), con θ = A⁻¹b: lo que
se espera que el juego suba P(L) más un premio por lo poco que se sabe de él. Al conocer la recompensa r, A crece
en x·xᵀ y b en r·x; A⁻¹ se actualiza con Sherman–Morrison, sin invertir matrices. A empieza en la identidad.

La recompensa es cuánto subió P(L) de la habilidad del momento después de jugarlo (nunca el XP).
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

ALFA = 0.5  # SPEC §8.3
DECIMALES = 6

Vector = list[float]
Matriz = list[list[float]]


def identidad(d: int) -> Matriz:
    return [[1.0 if i == j else 0.0 for j in range(d)] for i in range(d)]


def por(matriz: Matriz, x: Sequence[float]) -> Vector:
    return [sum(a * b for a, b in zip(fila, x, strict=True)) for fila in matriz]


def punto(x: Sequence[float], y: Sequence[float]) -> float:
    return sum(a * b for a, b in zip(x, y, strict=True))


@dataclass
class Brazo:
    """Estado de un brazo. `n` cuenta las recompensas que ya recibió."""

    a_inv: Matriz
    b: Vector
    n: int = 0

    @classmethod
    def nuevo(cls, d: int) -> "Brazo":
        return cls(identidad(d), [0.0] * d, 0)

    @property
    def d(self) -> int:
        return len(self.b)

    def theta(self) -> Vector:
        return por(self.a_inv, self.b)

    def puntaje(self, x: Sequence[float], alfa: float = ALFA) -> float:
        """θᵀx + α·√(xᵀA⁻¹x)."""
        incertidumbre = max(punto(x, por(self.a_inv, x)), 0.0)
        return punto(self.theta(), x) + alfa * math.sqrt(incertidumbre)

    def actualizar(self, x: Sequence[float], recompensa: float) -> None:
        """A ← A + x·xᵀ (con Sherman–Morrison sobre A⁻¹) y b ← b + r·x."""
        ax = por(self.a_inv, x)  # A⁻¹x (A⁻¹ es simétrica, así que xᵀA⁻¹ = (A⁻¹x)ᵀ)
        denominador = 1.0 + punto(x, ax)
        self.a_inv = [
            [round(self.a_inv[i][j] - ax[i] * ax[j] / denominador, DECIMALES) for j in range(self.d)]
            for i in range(self.d)
        ]
        self.b = [round(bi + recompensa * xi, DECIMALES) for bi, xi in zip(self.b, x, strict=True)]
        self.n += 1


@dataclass
class Eleccion:
    brazo: str
    puntajes: dict[str, float] = field(default_factory=dict)


def elegir(
    contextos: dict[str, Sequence[float]],
    brazos: dict[str, Brazo],
    alfa: float = ALFA,
    ventaja: dict[str, float] | None = None,
) -> Eleccion:
    """El brazo de mayor puntaje entre los de `contextos` (cada uno con su propio x). Un brazo sin estado empieza
    nuevo. `ventaja` suma un valor fijo a algunos brazos (por ejemplo, para que la pregunta del Manual sea lo usual
    en el calentamiento). En un empate gana el primero, en el orden de `contextos`."""
    puntajes: dict[str, float] = {}
    for nombre, x in contextos.items():
        brazo = brazos.get(nombre) or Brazo.nuevo(len(x))
        puntajes[nombre] = round(brazo.puntaje(x, alfa) + (ventaja or {}).get(nombre, 0.0), DECIMALES)
    mejor = max(puntajes, key=lambda k: (puntajes[k], -list(contextos).index(k)))
    return Eleccion(mejor, puntajes)

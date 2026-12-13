"""Efecto de la invitación y de practicar: ITT (forma reducida, el resultado principal), 2SLS (el LATE, secundario)
y primera etapa, en numpy puro (HAC-34, SPEC §8.5, D17).

Sin `linearmodels` ni `statsmodels`: pesan demasiado para la función de Vercel.

Variables, por persona:
- Z: `servidores.pop_up_asignado` (el sorteo de la invitación extra a practicar), 1 o 0.
- D: práctica completada entre la ronda base y la ronda t (eventos `juego_completado` y `respuesta_pregunta`).
- Y_t: el resultado en la ronda t (`semana4` o `semana8`); Y_0, el mismo resultado en la base.
- Controles X: Y_0 y una variable por entidad (menos una, la de referencia).

    Primera etapa:  D   = a + π·Z + c·Y_0 + X'g + v
    Segunda etapa:  Y_t = b + β·D + d·Y_0 + X'h + e        (D instrumentada con Z: β es el LATE, el efecto
                                                            en quienes practican más por la invitación)
    ITT:            Y_t = b' + δ·Z + d'·Y_0 + X'h' + e'      (efecto de ser invitado: el principal)
    MCO simple:     Y_t = b'' + β_mco·D + d''·Y_0 + X'h'' + e''   (sesgado si quien más practica ya venía mejorando)

Errores estándar robustos HC1 (White con corrección n/(n-k)) e intervalos al 95 % con la normal (±1,96 EE).
La F de la primera etapa es la F clásica de π = 0; con un solo instrumento es la de Cragg-Donald (la regla es
F > 10). `f_robusta` es la misma prueba con el EE HC1.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

Z_95 = 1.959963984540054  # cuantil 0,975 de la normal estándar
N_MINIMO = 20  # con menos personas no se estima
N_MINIMO_POR_BRAZO = 10  # ni con menos de 10 por lado del sorteo (regla de grupos de 10)


@dataclass(frozen=True)
class Coeficiente:
    valor: float
    ee: float
    ic_bajo: float
    ic_alto: float

    def como_dict(self) -> dict[str, float]:
        return {"valor": self.valor, "ee": self.ee, "ic_bajo": self.ic_bajo, "ic_alto": self.ic_alto}


@dataclass(frozen=True)
class Estimacion:
    n: int
    n_z1: int
    n_z0: int
    efecto: Coeficiente  # β del 2SLS: cambio en Y_t por cada práctica más
    itt: Coeficiente  # δ: efecto de haber recibido la invitación
    primera_etapa: Coeficiente  # π: cuántas prácticas más hace quien recibió la invitación
    f_primera_etapa: float
    f_robusta: float
    mco: Coeficiente  # β del MCO simple, como referencia


class SinDatosSuficientes(ValueError):
    """No hay personas suficientes, falta un lado del sorteo o las variables no varían."""


def _coeficiente(valor: float, ee: float) -> Coeficiente:
    return Coeficiente(float(valor), float(ee), float(valor - Z_95 * ee), float(valor + Z_95 * ee))


def _inversa(matriz: np.ndarray) -> np.ndarray:
    """Inversa de X'X; si las columnas son colineales, SinDatosSuficientes."""
    if np.linalg.matrix_rank(matriz) < matriz.shape[0]:
        raise SinDatosSuficientes("Las variables son colineales.")
    return np.linalg.inv(matriz)


def mco(y: np.ndarray, X: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """MCO con EE robustos HC1. Devuelve (beta, ee_hc1, ee_clasico)."""
    n, k = X.shape
    if n <= k:
        raise SinDatosSuficientes("Hay más variables que personas.")
    xtx_inv = _inversa(X.T @ X)
    beta = xtx_inv @ X.T @ y
    u = y - X @ beta
    carne = (X * (u**2)[:, None]).T @ X
    v_hc1 = xtx_inv @ carne @ xtx_inv * n / (n - k)
    sigma2 = float(u @ u) / (n - k)
    return beta, np.sqrt(np.maximum(np.diag(v_hc1), 0)), np.sqrt(np.maximum(np.diag(xtx_inv) * sigma2, 0))


def dos_etapas(y: np.ndarray, X: np.ndarray, Zm: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """2SLS con EE robustos HC1. X: regresores (con la endógena), Zm: instrumentos (con los exógenos).

    β = (X̂'X̂)⁻¹ X̂'y con X̂ = Pz·X; los residuos usan X (no X̂)."""
    n, k = X.shape
    if n <= Zm.shape[1]:
        raise SinDatosSuficientes("Hay más instrumentos que personas.")
    x_hat = Zm @ (_inversa(Zm.T @ Zm) @ Zm.T @ X)
    pan = _inversa(x_hat.T @ x_hat)
    beta = pan @ x_hat.T @ y
    u = y - X @ beta
    carne = (x_hat * (u**2)[:, None]).T @ x_hat
    v_hc1 = pan @ carne @ pan * n / (n - k)
    return beta, np.sqrt(np.maximum(np.diag(v_hc1), 0))


def controles(y0: Sequence[float], grupos: Sequence[str | None]) -> np.ndarray:
    """Columnas de control: Y_0 y una variable 0/1 por entidad presente, menos la primera (referencia)."""
    columnas = [np.asarray(y0, dtype=float)]
    nombres = sorted({g or "" for g in grupos})
    for nombre in nombres[1:]:
        columnas.append(np.array([1.0 if (g or "") == nombre else 0.0 for g in grupos]))
    return np.column_stack(columnas)


def estimar(
    y: Sequence[float],
    d: Sequence[float],
    z: Sequence[int | bool],
    y0: Sequence[float],
    grupos: Sequence[str | None],
) -> Estimacion:
    """Primera etapa, 2SLS, ITT y MCO simple de Y_t sobre D (instrumentada con Z), con Y_0 y entidad.

    Lanza SinDatosSuficientes si hay menos de N_MINIMO personas, menos de 10 en un lado del sorteo, si nadie
    practicó distinto o si las variables son colineales."""
    y_ = np.asarray(y, dtype=float)
    d_ = np.asarray(d, dtype=float)
    z_ = np.asarray([1.0 if v else 0.0 for v in z])
    n = len(y_)
    if not (len(d_) == len(z_) == len(y0) == len(grupos) == n):
        raise ValueError("Las variables deben tener el mismo largo.")
    n_z1 = int(z_.sum())
    if n < N_MINIMO or min(n_z1, n - n_z1) < N_MINIMO_POR_BRAZO:
        raise SinDatosSuficientes("No hay personas suficientes en cada lado del sorteo.")
    if not (np.all(np.isfinite(y_)) and np.all(np.isfinite(d_)) and np.all(np.isfinite(np.asarray(y0, dtype=float)))):
        raise ValueError("Hay valores que no son números.")
    if np.ptp(d_) == 0:
        raise SinDatosSuficientes("Todas las personas practicaron lo mismo.")

    unos = np.ones((n, 1))
    w = controles(y0, grupos)
    instrumentos = np.column_stack([unos, z_, w])
    regresores = np.column_stack([unos, d_, w])

    pi, ee_pi, ee_pi_clasico = mco(d_, instrumentos)
    if ee_pi_clasico[1] == 0 or ee_pi[1] == 0:
        raise SinDatosSuficientes("La primera etapa no tiene variación.")
    f_clasica = float((pi[1] / ee_pi_clasico[1]) ** 2)
    f_robusta = float((pi[1] / ee_pi[1]) ** 2)

    beta, ee_beta = dos_etapas(y_, regresores, instrumentos)
    delta, ee_delta, _ = mco(y_, instrumentos)
    beta_mco, ee_mco, _ = mco(y_, regresores)
    return Estimacion(
        n=n,
        n_z1=n_z1,
        n_z0=n - n_z1,
        efecto=_coeficiente(beta[1], ee_beta[1]),
        itt=_coeficiente(delta[1], ee_delta[1]),
        primera_etapa=_coeficiente(pi[1], ee_pi[1]),
        f_primera_etapa=f_clasica,
        f_robusta=f_robusta,
        mco=_coeficiente(beta_mco[1], ee_mco[1]),
    )

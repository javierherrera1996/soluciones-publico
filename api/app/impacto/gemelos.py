"""Gemelo de resultados (HAC-36, SPEC §8.5): qué entidad (o canal) se parece más a otra, sin exponer personas.

Decisión: los gemelos son **por grupo** (entidad o canal de atención), nunca por persona. El PRD proponía buscar
el gemelo de cada servidor; eso mostraría el perfil de una persona y choca con «Anónimo y agregado».

Cómo se calcula:
1. Cada grupo con 10 personas o más se resume en un vector de promedios: dominio por dimensión (técnica,
   socioemocional y estratégica, P(L) de hoy), índices de confianza de su última ronda (confianza,
   confiabilidad, generosidad, equidad y cooperación) y práctica por semana.
2. Cada variable se estandariza entre los grupos del mismo tipo (se le resta el promedio y se divide por la
   desviación), para que la práctica (decenas) no pese más que un índice (de 0 a 1) y para comparar perfiles
   relativos: «más empático que el promedio», no «empático».
3. Similitud coseno entre los vectores estandarizados (de -1 a 1). El gemelo es el otro grupo más similar.
4. «En qué se parecen»: las dos variables con la menor diferencia; «en qué se diferencian»: las dos con la mayor,
   con su dirección.
Los grupos de menos de 10 personas no entran: salen como «grupo pequeño», sin gemelo y sin número.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np

VARIABLES = (
    "dominio_tecnica",
    "dominio_socioemocional",
    "dominio_estrategica",
    "confianza",
    "confiabilidad",
    "generosidad",
    "equidad",
    "cooperacion",
    "practica_semanal",
)


@dataclass(frozen=True)
class Grupo:
    nombre: str
    n: int
    valores: Mapping[str, float | None]  # promedio de cada variable en el grupo


def similitud_coseno(a: np.ndarray, b: np.ndarray) -> float:
    norma = float(np.linalg.norm(a) * np.linalg.norm(b))
    return 0.0 if norma == 0 else float(a @ b) / norma


def _estandarizar(matriz: np.ndarray) -> np.ndarray:
    """Columna por columna: (x - promedio) / desviación; una variable que no varía queda en 0.
    Un valor faltante toma el promedio de su columna (z = 0): no acerca ni aleja."""
    salida = np.zeros_like(matriz)
    for j in range(matriz.shape[1]):
        columna = matriz[:, j]
        validos = columna[np.isfinite(columna)]
        if len(validos) == 0:
            continue
        promedio, desviacion = float(validos.mean()), float(validos.std())
        llena = np.where(np.isfinite(columna), columna, promedio)
        salida[:, j] = 0.0 if desviacion == 0 else (llena - promedio) / desviacion
    return salida


def gemelos(grupos: Sequence[Grupo], minimo: int) -> list[dict]:
    """Para cada grupo, su gemelo entre los demás grupos del mismo tipo (formato `impacto_gemelos`)."""
    elegibles = [g for g in grupos if g.n >= minimo]
    resultado: dict[str, dict] = {}
    if len(elegibles) >= 2:
        matriz = np.array(
            [[np.nan if g.valores.get(v) is None else float(g.valores[v]) for v in VARIABLES] for g in elegibles]
        )
        z = _estandarizar(matriz)
        for i, grupo in enumerate(elegibles):
            similitudes = [(similitud_coseno(z[i], z[j]), j) for j in range(len(elegibles)) if j != i]
            mejor, j = max(similitudes, key=lambda par: (par[0], -par[1]))
            diferencia = z[i] - z[j]
            orden = np.argsort(np.abs(diferencia), kind="stable")
            resultado[grupo.nombre] = {
                "grupo": grupo.nombre,
                "n": grupo.n,
                "pequeno": False,
                "gemelo": elegibles[j].nombre,
                "similitud": round(mejor, 4),
                "parecidos": [VARIABLES[k] for k in orden[:2]],
                "diferencias": [
                    {"variable": VARIABLES[k], "direccion": "mas" if diferencia[k] > 0 else "menos"}
                    for k in orden[::-1][:2]
                ],
            }
    salida = []
    for grupo in grupos:
        if grupo.nombre in resultado:
            salida.append(resultado[grupo.nombre])
        else:
            pequeno = grupo.n < minimo
            salida.append({
                "grupo": grupo.nombre,
                "n": None if pequeno else grupo.n,
                "pequeno": pequeno,
                "gemelo": None,
                "similitud": None,
                "parecidos": [],
                "diferencias": [],
            })
    return salida

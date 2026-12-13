"""Citas literales del Manual para los juegos sin IA (¿Qué le faltó?, Termómetro y La fila).

Toda cita que muestra un juego («Lo dice el Manual, p. N») tiene que estar tal cual en el Manual V3. Se comprueba con
`cita_en_texto` de `app/preguntas/citas.py` (las mismas reglas del banco de preguntas) contra:

1. las citas de su entrada en `docs/contexto/datos/manual_indice.json`, en la misma página impresa, o
2. el texto de esa página del Manual (`docs/contexto/datos/manual_por_pagina.txt`), para frases que el índice no
   recoge, como la lista de grupos con turno prioritario (capítulo II, páginas 9 y 10).

Lo usan `scripts/cargar_juegos.py`, las pruebas del contenido y el generador de ítems. La API no lo necesita: el
contenido llega a la base ya verificado.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.preguntas.citas import cita_en_texto

RAIZ = Path(__file__).resolve().parents[3]
INDICE = RAIZ / "docs" / "contexto" / "datos" / "manual_indice.json"
POR_PAGINA = RAIZ / "docs" / "contexto" / "datos" / "manual_por_pagina.txt"
REFERENCIA = "Manual de Servicio a la Ciudadanía V3, capítulo {capitulo}, página {pagina}"
_SEPARADOR = re.compile(r"^===== PDF p\. (\d+) \| Capítulo (\w+) \| página impresa (\d+) =====$", re.M)


class Manual:
    """El índice de citas y el texto por página del Manual V3, para buscar y verificar citas."""

    def __init__(self, indice: Mapping[str, Any], paginas: Mapping[tuple[str, int], str]):
        self.entradas: dict[str, list[dict[str, Any]]] = {e["id"]: list(e["citas"]) for e in indice["entradas"]}
        self.paginas = dict(paginas)

    @classmethod
    def desde_archivos(cls, indice: Path = INDICE, por_pagina: Path = POR_PAGINA) -> Manual:
        datos = json.loads(indice.read_text(encoding="utf-8"))
        paginas: dict[tuple[str, int], str] = {}
        if por_pagina.is_file():
            partes = _SEPARADOR.split(por_pagina.read_text(encoding="utf-8"))
            for i in range(1, len(partes) - 3, 4):
                clave = (partes[i + 1], int(partes[i + 2]))
                paginas[clave] = paginas.get(clave, "") + "\n" + partes[i + 3]
        return cls(datos, paginas)

    # Construir fuentes ---------------------------------------------------------------------------

    def fuente(self, entrada: str, cita: int) -> dict[str, Any]:
        """La fuente (formato `fuente`) de la cita número `cita` de una entrada del índice."""
        c = self.entradas[entrada][cita]
        return {
            "tipo": "manual",
            "referencia": REFERENCIA.format(capitulo=c["capitulo"], pagina=c["impresa"]),
            "texto": c["texto"],
            "capitulo": c["capitulo"],
            "pagina": c["impresa"],
            "entrada": entrada,
            "cita": cita,
        }

    def fuente_de_pagina(self, capitulo: str, pagina: int, texto: str, entrada: str | None = None) -> dict[str, Any]:
        """Una fuente con una frase de la página que el índice no trae. Lanza ValueError si no está en esa página."""
        if not cita_en_texto(texto, self.paginas.get((capitulo, pagina))):
            raise ValueError(f"La frase no está en el capítulo {capitulo}, página {pagina}: {texto[:60]!r}")
        fuente: dict[str, Any] = {
            "tipo": "manual",
            "referencia": REFERENCIA.format(capitulo=capitulo, pagina=pagina),
            "texto": texto,
            "capitulo": capitulo,
            "pagina": pagina,
        }
        if entrada:
            fuente["entrada"] = entrada
        return fuente

    def buscar(self, texto: str, entrada: str | None = None) -> dict[str, Any] | None:
        """La fuente de una cita del índice que contiene `texto` (primero en `entrada`, después en todas)."""
        orden = [entrada] if entrada in self.entradas else []
        orden += [e for e in self.entradas if e != entrada]
        for e in orden:
            for i, c in enumerate(self.entradas[e]):
                if cita_en_texto(texto, c["texto"]):
                    return self.fuente(e, i)
        return None

    # Verificar -----------------------------------------------------------------------------------

    def verificada(self, fuente: Mapping[str, Any]) -> bool:
        """True si la fuente es del Manual y su texto está tal cual en su entrada (en esa página) o en su página."""
        if fuente.get("tipo") != "manual":
            return False
        texto, capitulo, pagina = fuente.get("texto"), fuente.get("capitulo"), fuente.get("pagina")
        if not texto or not capitulo or not pagina:
            return False
        for c in self.entradas.get(fuente.get("entrada") or "", []):
            if c["capitulo"] == capitulo and c["impresa"] == pagina and cita_en_texto(texto, c["texto"]):
                return True
        return cita_en_texto(texto, self.paginas.get((capitulo, pagina)))


@lru_cache
def manual() -> Manual:
    return Manual.desde_archivos()


def fuentes_de(item: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """Todas las fuentes de un ítem de juego: las generales y las de cada opción o persona."""
    fuentes = list(item.get("fuentes") or [])
    for nodo in item.get("nodos") or []:
        fuentes += [o["fuente"] for o in nodo.get("opciones") or []]
    fuentes += [p["fuente"] for p in item.get("personas") or []]
    return fuentes


def citas_sin_verificar(item: Mapping[str, Any], m: Manual | None = None) -> list[str]:
    """Las citas del ítem que no están tal cual en el Manual (vacía si todas lo están)."""
    m = m or manual()
    return [str(f.get("texto"))[:80] for f in fuentes_de(item) if not m.verificada(f)]

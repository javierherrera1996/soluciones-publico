"""Verifica que la cita de una pregunta aparezca literal en su documento (SPEC §7).

Se compara después de normalizar lo que no cambia el sentido: mayúsculas, espacios y saltos de
línea, comillas y guiones tipográficos, y la forma Unicode (NFC). No se quitan tildes ni signos:
una cita con otra palabra, otra tilde u otro número no es la misma cita.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Iterable, Mapping
from typing import Any

_EQUIVALENTES = str.maketrans(
    {
        "‘": "'", "’": "'", "‚": "'", "‛": "'", "′": "'",
        "“": '"', "”": '"', "„": '"', "«": '"', "»": '"', "″": '"',
        "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "−": "-",
        " ": " ", " ": " ", " ": " ", "​": "",
        "…": "...",
    }
)
_ESPACIOS = re.compile(r"\s+")
# Al final de una cita se toleran comillas y puntuación de cierre que el modelo o la persona suelen agregar o quitar.
_BORDES = " \"'.,;:"


def normalizar(texto: str) -> str:
    """Forma canónica para comparar citas: NFC, comillas y guiones simples, un solo espacio, minúsculas."""
    t = unicodedata.normalize("NFC", texto).translate(_EQUIVALENTES)
    # Palabras cortadas al final de la línea en textos copiados de PDF: «aten-\nción» → «atención».
    t = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", t)
    return _ESPACIOS.sub(" ", t).strip().casefold()


def cita_en_texto(cita: str | None, texto: str | None) -> bool:
    """True si `cita`, normalizada y sin comillas ni puntuación en los bordes, aparece dentro de `texto`."""
    if not cita or not texto:
        return False
    aguja = normalizar(cita).strip(_BORDES)
    if len(aguja) < 12:  # una cita de dos palabras aparece en cualquier texto: no prueba nada
        return False
    return aguja in normalizar(texto)


def fuentes_verificadas(
    fuentes: Iterable[Mapping[str, Any]],
    texto_de_documento: Callable[[str], str | None],
) -> bool:
    """Calcula `cita_verificada` para una pregunta.

    - Cada fuente de tipo `documento` debe traer `documento_id` y un `texto` que aparezca literal en ese
      documento (`texto_de_documento` lo busca; si no existe, devuelve None).
    - Las demás fuentes no se comparan aquí: las semillas del Manual ya vienen copiadas tal cual por
      `armar_cursos.py`, y las que escribe un admin sin citar un documento quedan bajo su responsabilidad.
    - Sin fuentes no hay pregunta: devuelve False.
    """
    lista = list(fuentes)
    if not lista:
        return False
    for fuente in lista:
        if fuente.get("tipo") != "documento":
            continue
        doc_id = fuente.get("documento_id")
        if not doc_id or not cita_en_texto(fuente.get("texto"), texto_de_documento(str(doc_id))):
            return False
    return True

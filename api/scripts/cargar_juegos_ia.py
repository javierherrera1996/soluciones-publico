"""Carga el contenido de los juegos con IA: los casos con sus citas (`casos.fuentes`) y las frases de Tradúcelo
claro (`frases_traducelo`). Necesita la migración 0012.

Uso, desde api/ (con requirements-dev.txt, que trae jsonschema):

    .venv/bin/python scripts/cargar_juegos_ia.py --validar   # solo valida; no se conecta a la base
    .venv/bin/python scripts/cargar_juegos_ia.py             # valida y hace upsert (usa DATABASE_URL)

Valida los casos como `cargar_contenido.py` (contrato `caso_contenido`, sin id ni orden repetidos) y las frases
contra `traducelo_contenido`. Además revisa que cada cita del Manual esté, letra por letra, en la página que dice
(docs/contexto/datos/manual_por_pagina.txt). Si algo falla, no carga nada. Todo va en una sola transacción y se
puede correr las veces que haga falta: el upsert es por id y no borra nada.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

API = Path(__file__).resolve().parents[1]
RAIZ = API.parent
if str(API) not in sys.path:
    sys.path.insert(0, str(API))

from scripts.cargar_contenido import CASOS, COLUMNAS, _validador, validar  # noqa: E402

FRASES = RAIZ / "contenido" / "juegos" / "traducelo_claro.json"
MANUAL = RAIZ / "docs" / "contexto" / "datos" / "manual_por_pagina.txt"
COLUMNAS_FRASE = ("titulo", "contexto", "frase_funcionario", "problemas", "datos_obligatorios", "version_clara",
                  "tiempo_s", "habilidades", "dificultad_b", "fuentes", "orden")


def paginas_del_manual(ruta: Path = MANUAL) -> dict[int, str]:
    """El texto del Manual por página del PDF («===== PDF p. N | ...»)."""
    paginas: dict[int, list[str]] = {}
    actual = None
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        if m := re.match(r"^===== PDF p\. (\d+) \|", linea):
            actual = int(m.group(1))
            paginas[actual] = []
        elif actual is not None:
            paginas[actual].append(linea)
    return {n: "\n".join(lineas) for n, lineas in paginas.items()}


def citas_sin_verificar(fuentes: list[dict[str, Any]], paginas: dict[int, str]) -> list[str]:
    """Las citas del Manual que no están tal cual en su página (o en la siguiente, si la cita sigue allá)."""
    from app.preguntas.citas import cita_en_texto

    malas = []
    for f in fuentes:
        if f.get("tipo") != "manual":
            continue
        pdf = f.get("pagina_pdf")
        texto = paginas.get(pdf, "") + "\n" + paginas.get((pdf or 0) + 1, "")
        if not cita_en_texto(f.get("texto"), texto):
            malas.append(f"«{str(f.get('texto'))[:50]}…» no está en la página {pdf} del PDF")
    return malas


def validar_frases(ruta: Path = FRASES) -> tuple[list[dict[str, Any]], list[str]]:
    if not ruta.is_file():
        return [], [f"{ruta.name}: no existe ({ruta})"]
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        return [], [f"{ruta.name}: no es un JSON válido ({e})"]
    fallas = sorted(_validador("traducelo_contenido").iter_errors(datos), key=lambda f: [str(p) for p in f.path])
    if fallas:
        return [], [f"{ruta.name}: {'/'.join(map(str, f.path)) or '(raíz)'}: {f.message}" for f in fallas]
    frases = datos["frases"]
    errores = []
    for campo in ("id", "orden"):
        valores = [f[campo] for f in frases]
        errores += [f"{ruta.name}: el {campo} {v} está repetido" for v in sorted({v for v in valores if valores.count(v) > 1}, key=str)]
    return frases, errores


def cargar(casos: list[dict[str, Any]], frases: list[dict[str, Any]]) -> tuple[int, int]:
    from sqlalchemy.dialects.postgresql import insert

    from app.db.modelos import Caso, FraseTraducelo
    from app.db.sesion import motor

    columnas_caso = (*COLUMNAS, "fuentes")
    filas_casos = [{"id": c["id"], **{col: c.get(col) for col in columnas_caso}} for c in casos]
    de_casos = insert(Caso.__table__)
    de_casos = de_casos.on_conflict_do_update(index_elements=["id"],
                                              set_={col: de_casos.excluded[col] for col in columnas_caso})
    filas_frases = [{"id": f["id"], **{col: f[col] for col in COLUMNAS_FRASE}} for f in frases]
    de_frases = insert(FraseTraducelo.__table__)
    de_frases = de_frases.on_conflict_do_update(index_elements=["id"],
                                                set_={col: de_frases.excluded[col] for col in COLUMNAS_FRASE})
    with motor().begin() as conexion:
        if filas_casos:
            conexion.execute(de_casos, filas_casos)
        if filas_frases:
            conexion.execute(de_frases, filas_frases)
    return len(filas_casos), len(filas_frases)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Valida y carga los casos con citas y las frases de Tradúcelo.")
    parser.add_argument("--validar", action="store_true", help="solo valida; no se conecta a la base")
    parser.add_argument("--dir", type=Path, default=CASOS, help=f"carpeta con los casos (por defecto {CASOS})")
    parser.add_argument("--frases", type=Path, default=FRASES, help=f"archivo de las frases (por defecto {FRASES})")
    args = parser.parse_args(argv)

    con_nombre, errores = validar(args.dir)
    casos = [c for _, c in con_nombre]
    frases, errores_frases = validar_frases(args.frases)
    errores += errores_frases
    if MANUAL.is_file():
        paginas = paginas_del_manual()
        for c in casos:
            errores += [f"{c['id']}: {m}" for m in citas_sin_verificar(c.get("fuentes") or [], paginas)]
        for f in frases:
            errores += [f"{f['id']}: {m}" for m in citas_sin_verificar(f["fuentes"], paginas)]
    else:
        print(f"Aviso: no está {MANUAL}; las citas no se revisaron contra el texto del Manual.")
    for error in errores:
        print(f"✗ {error}")
    if errores:
        print(f"Errores: {len(errores)}. No se cargó nada.")
        return 1
    con_citas = sum(1 for c in casos if c.get("fuentes"))
    print(f"Casos válidos: {len(casos)} ({con_citas} con citas). Frases válidas: {len(frases)}.")
    if args.validar:
        return 0
    n_casos, n_frases = cargar(casos, frases)
    print(f"Listo: {n_casos} casos y {n_frases} frases cargados (upsert por id).")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Carga los casos de ¿Qué le faltó?, Termómetro y La fila en la tabla `juegos_items` (migración 0011).

Uso, desde api/ (con requirements-dev.txt, que trae jsonschema):

    .venv/bin/python scripts/cargar_juegos.py --validar     # solo valida; no se conecta a la base
    .venv/bin/python scripts/cargar_juegos.py               # valida y hace upsert (usa DATABASE_URL)
    .venv/bin/python scripts/cargar_juegos.py --carpeta otra/carpeta

Lee `contenido/juegos/<juego>.json` (`{"juego": ..., "items": [...]}`). Cada ítem tiene que cumplir
`contratos/schemas/juego_<juego>_contenido.schema.json`, empezar por su prefijo (`qlf-`, `term-`, `fila-`), cumplir
las reglas de su juego (`app/juegos/contenido.py`) y traer todas sus citas tal cual en el Manual V3 (se buscan con
`app/preguntas/citas.py` en el índice y en el texto por página). Si uno falla, no se carga nada.

Todo va en una sola transacción, con upsert por id: el archivo manda (contenido, estado y dificultad); una fila que
ya existe solo se actualiza si algo cambió, así que correr el script dos veces no cambia nada. No borra ninguna:
las partidas apuntan a los casos. Para sacar uno, se pone `"estado": "descartado"` en el archivo y se vuelve a cargar.
"""

import argparse
import sys
from collections import Counter
from pathlib import Path
from typing import Any

API = Path(__file__).resolve().parents[1]
if str(API) not in sys.path:
    sys.path.insert(0, str(API))

from app.juegos.contenido import CARPETA, leer  # noqa: E402
from app.juegos.manual import manual  # noqa: E402

COLUMNAS = ("juego", "titulo", "habilidades", "contenido", "dificultad_b", "estado")


def fila(juego: str, item: dict[str, Any]) -> dict[str, Any]:
    return {"id": item["id"], "juego": juego, "titulo": item["titulo"], "habilidades": list(item["habilidades"]),
            "contenido": item, "dificultad_b": float(item["dificultad_b"]), "estado": item["estado"]}


def sentencia_upsert():
    """INSERT ... ON CONFLICT (id) DO UPDATE solo si alguna columna cambió (Postgres)."""
    from sqlalchemy import func, or_
    from sqlalchemy.dialects.postgresql import insert

    from app.db.modelos import JuegoItem

    tabla = JuegoItem.__table__
    sentencia = insert(tabla)
    return sentencia.on_conflict_do_update(
        index_elements=["id"],
        set_={**{c: sentencia.excluded[c] for c in COLUMNAS}, "actualizado": func.now()},
        where=or_(*(tabla.c[c].is_distinct_from(sentencia.excluded[c]) for c in COLUMNAS)),
    )


def cargar(filas: list[dict[str, Any]]) -> int:
    from app.db.sesion import motor

    with motor().begin() as conexion:
        conexion.execute(sentencia_upsert(), filas)
    return len(filas)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Valida los casos de contenido/juegos y los carga en juegos_items.")
    parser.add_argument("--validar", action="store_true", help="solo valida; no se conecta a la base")
    parser.add_argument("--carpeta", type=Path, default=CARPETA, help=f"carpeta con los JSON (por defecto {CARPETA})")
    args = parser.parse_args(argv)

    items, errores = leer(args.carpeta, manual())
    if not items and not errores:
        errores.append(f"{args.carpeta}: no hay casos")
    por_juego = Counter(j for j, _ in items)
    aprobados = Counter(j for j, it in items if it.get("estado") == "aprobado")
    for juego, n in sorted(por_juego.items()):
        print(f"✓ {juego}: {n} casos ({aprobados[juego]} aprobados)")
    for error in errores:
        print(f"✗ {error}")
    if errores:
        print(f"Errores: {len(errores)}. No se cargó ningún caso.")
        return 1
    if args.validar:
        print(f"Casos válidos: {len(items)}.")
        return 0
    from sqlalchemy.exc import IntegrityError, OperationalError

    try:
        cargados = cargar([fila(j, it) for j, it in items])
    except (IntegrityError, OperationalError) as e:
        print(f"✗ La base rechazó la carga: {getattr(e, 'orig', e)}")
        print("No se cargó ningún caso. ¿Ya se aplicó la migración 0011?")
        return 1
    print(f"Casos cargados en la tabla juegos_items: {cargados}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

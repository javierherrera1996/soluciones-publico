"""Carga contenido/casos/*.json en la tabla `casos` y contenido/rubrica.json en `rubricas` (SPEC §4 y §6).

Uso, desde api/ (con requirements-dev.txt, que trae jsonschema):

    .venv/bin/python scripts/cargar_contenido.py --validar   # solo valida; no se conecta a la base
    .venv/bin/python scripts/cargar_contenido.py             # valida y hace upsert en casos y rubricas
                                                             # (usa DATABASE_URL)
    .venv/bin/python scripts/cargar_contenido.py --dir otra/carpeta --rubrica otra/rubrica.json

Cada caso se valida contra contratos/schemas/caso_contenido.schema.json, y además se revisa que no se
repitan `id` ni `orden`. La rúbrica se valida contra contratos/schemas/rubrica.schema.json, sin criterios
repetidos. Si un archivo falla, no se carga nada. Todo va en una sola transacción. El upsert de casos es
por `id`: un caso que ya existe se actualiza y ninguno se borra (las respuestas apuntan a los casos). La
rúbrica se guarda con id 'principal': la API la lee de la base porque en Vercel no tiene `contenido/`.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

API = Path(__file__).resolve().parents[1]
RAIZ = API.parent
if str(API) not in sys.path:
    sys.path.insert(0, str(API))

SCHEMAS = RAIZ / "contratos" / "schemas"
CASOS = RAIZ / "contenido" / "casos"
RUBRICA = RAIZ / "contenido" / "rubrica.json"
RUBRICA_ID = "principal"
COLUMNAS = ("titulo", "habilidades", "enunciado", "canal", "respuesta_modelo", "perfil", "dificultad_b", "orden")


def _validador(nombre: str = "caso_contenido"):
    from jsonschema import Draft202012Validator
    from referencing import Registry, Resource

    schemas = [json.loads(r.read_text(encoding="utf-8")) for r in sorted(SCHEMAS.glob("*.schema.json"))]
    registro = Registry().with_resources((s["$id"], Resource.from_contents(s)) for s in schemas if "$id" in s)
    esquema = json.loads((SCHEMAS / f"{nombre}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(esquema, registry=registro, format_checker=Draft202012Validator.FORMAT_CHECKER)


def validar(directorio: Path) -> tuple[list[tuple[str, dict[str, Any]]], list[str]]:
    """Devuelve los casos válidos como (archivo, caso) y la lista de errores."""
    rutas = sorted(directorio.glob("*.json"))
    if not rutas:
        return [], [f"no hay casos (*.json) en {directorio}"]
    validador = _validador()
    casos: list[tuple[str, dict[str, Any]]] = []
    errores: list[str] = []
    por_id: dict[str, str] = {}
    por_orden: dict[int, str] = {}
    for ruta in rutas:
        try:
            caso = json.loads(ruta.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            errores.append(f"{ruta.name}: no es un JSON válido ({e})")
            continue
        fallas = sorted(validador.iter_errors(caso), key=lambda f: [str(p) for p in f.path])
        errores += [f"{ruta.name}: {'/'.join(map(str, f.path)) or '(raíz)'}: {f.message}" for f in fallas]
        if fallas:
            continue
        if caso["id"] in por_id:
            errores.append(f"{ruta.name}: el id {caso['id']} ya está en {por_id[caso['id']]}")
            continue
        if caso["orden"] in por_orden:
            errores.append(f"{ruta.name}: el orden {caso['orden']} ya está en {por_orden[caso['orden']]}")
            continue
        por_id[caso["id"]], por_orden[caso["orden"]] = ruta.name, ruta.name
        casos.append((ruta.name, caso))
    return casos, errores


def validar_rubrica(ruta: Path) -> tuple[dict[str, Any] | None, list[str]]:
    """Devuelve la rúbrica si es válida (schema `rubrica` y sin criterios repetidos) y la lista de errores."""
    if not ruta.is_file():
        return None, [f"{ruta.name}: no existe ({ruta})"]
    try:
        rubrica = json.loads(ruta.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        return None, [f"{ruta.name}: no es un JSON válido ({e})"]
    fallas = sorted(_validador("rubrica").iter_errors(rubrica), key=lambda f: [str(p) for p in f.path])
    if fallas:
        return None, [f"{ruta.name}: {'/'.join(map(str, f.path)) or '(raíz)'}: {f.message}" for f in fallas]
    ids = [c["id"] for c in rubrica["criterios"]]
    repetidos = sorted({i for i in ids if ids.count(i) > 1})
    if repetidos:
        return None, [f"{ruta.name}: criterios repetidos: {', '.join(repetidos)}"]
    return rubrica, []


def cargar(casos: list[dict[str, Any]], rubrica: dict[str, Any] | None = None) -> int:
    """Upsert por id en la tabla casos y, si viene, de la rúbrica 'principal' en rubricas, en una sola
    transacción. Devuelve cuántos casos se escribieron."""
    from sqlalchemy import func
    from sqlalchemy.dialects.postgresql import insert

    from app.db.modelos import Caso, Rubrica
    from app.db.sesion import motor

    filas = [{"id": c["id"], **{col: c.get(col) for col in COLUMNAS}} for c in casos]
    sentencia = insert(Caso.__table__)
    sentencia = sentencia.on_conflict_do_update(
        index_elements=["id"], set_={col: sentencia.excluded[col] for col in COLUMNAS}
    )
    with motor().begin() as conexion:
        if rubrica is not None:
            de_rubrica = insert(Rubrica.__table__)
            de_rubrica = de_rubrica.on_conflict_do_update(
                index_elements=["id"], set_={"criterios": de_rubrica.excluded.criterios, "actualizado": func.now()}
            )
            conexion.execute(de_rubrica, {"id": RUBRICA_ID, "criterios": rubrica["criterios"]})
        conexion.execute(sentencia, filas)
    return len(filas)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Valida los casos y la rúbrica de contenido/ y los carga en las tablas casos y rubricas."
    )
    parser.add_argument("--validar", action="store_true", help="solo valida; no se conecta a la base")
    parser.add_argument("--dir", type=Path, default=CASOS, help=f"carpeta con los casos (por defecto {CASOS})")
    parser.add_argument("--rubrica", type=Path, default=RUBRICA, help=f"archivo de la rúbrica (por defecto {RUBRICA})")
    args = parser.parse_args(argv)

    casos, errores = validar(args.dir)
    rubrica, errores_rubrica = validar_rubrica(args.rubrica)
    errores += errores_rubrica
    for nombre, caso in casos:
        print(f"✓ {nombre} ({caso['id']})")
    if rubrica is not None:
        print(f"✓ {args.rubrica.name} (rúbrica, {len(rubrica['criterios'])} criterios)")
    for error in errores:
        print(f"✗ {error}")
    if errores:
        print(f"Errores: {len(errores)}. No se cargó ningún caso. Tampoco la rúbrica.")
        return 1
    if args.validar:
        print(f"Casos válidos: {len(casos)}. Rúbrica válida.")
        return 0
    print(f"Casos cargados en la tabla casos: {cargar([c for _, c in casos], rubrica)}.")
    print(f"Rúbrica guardada en la tabla rubricas con id '{RUBRICA_ID}'.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Valida contratos/ y contenido/.

contratos/: cada schema es un JSON Schema válido y cada ejemplo cumple el suyo.
Regla de nombres: contratos/ejemplos/<nombre>.json o <nombre>.<variante>.json
se valida contra contratos/schemas/<nombre>.schema.json.

contenido/ (HAC-15): cada contenido/casos/<id>.json cumple caso_contenido, su "id" es <id>
y ningún "orden" se repite; contenido/rubrica.json cumple rubrica y no repite criterios.

Lo que todavía no exista (contratos/schemas, contenido/casos, contenido/rubrica.json)
no tiene nada que validar y sale en verde.
"""

import json
import pathlib
import sys

from jsonschema import validators
from referencing import Registry, Resource

REPO = pathlib.Path(__file__).resolve().parents[2]
RAIZ = REPO / "contratos"
CONTENIDO = REPO / "contenido"


def leer(ruta: pathlib.Path, problemas: list[str]):
    """Devuelve el JSON del archivo, o None si está mal formado (y anota el problema)."""
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        problemas.append(f"JSON mal formado (línea {e.lineno}, columna {e.colno}): {e.msg}")
        return None


def segun_schema(schema: dict, datos, registro: Registry) -> list[str]:
    clase = validators.validator_for(schema)
    validador = clase(schema, registry=registro, format_checker=clase.FORMAT_CHECKER)
    return [f"{'/'.join(map(str, f.path)) or '(raíz)'}: {f.message}" for f in validador.iter_errors(datos)]


def reportar(etiqueta: str, problemas: list[str]) -> int:
    for p in problemas:
        print(f"✗ {etiqueta}: {p}")
    if not problemas:
        print(f"✓ {etiqueta}")
    return len(problemas)


def validar_contenido(schemas: dict, registro: Registry) -> tuple[int, int]:
    """Valida contenido/rubrica.json y contenido/casos/*.json. Devuelve (casos, errores)."""
    errores = 0
    rubrica = CONTENIDO / "rubrica.json"
    if rubrica.is_file():
        problemas: list[str] = []
        datos = leer(rubrica, problemas)
        if datos is not None and "rubrica" not in schemas:
            problemas.append("falta contratos/schemas/rubrica.schema.json")
        elif datos is not None:
            problemas += segun_schema(schemas["rubrica"], datos, registro)
            criterios = datos.get("criterios") if isinstance(datos, dict) else None
            ids = [c.get("id") for c in criterios if isinstance(c, dict)] if isinstance(criterios, list) else []
            for repetido in sorted({i for i in ids if ids.count(i) > 1}, key=str):
                problemas.append(f"criterios: el criterio «{repetido}» está repetido")
        errores += reportar("contenido/rubrica.json", problemas)

    casos_dir = CONTENIDO / "casos"
    rutas = sorted(casos_dir.glob("*.json")) if casos_dir.is_dir() else []
    if rutas and "caso_contenido" not in schemas:
        print("✗ contenido/casos: falta contratos/schemas/caso_contenido.schema.json")
        return len(rutas), errores + 1
    ordenes: dict[int, list[str]] = {}
    for ruta in rutas:
        problemas = []
        datos = leer(ruta, problemas)
        if datos is not None:
            problemas += segun_schema(schemas["caso_contenido"], datos, registro)
            if isinstance(datos, dict):
                if datos.get("id") != ruta.stem:
                    problemas.append(f"id: «{datos.get('id')}» no coincide con el nombre del archivo (debe ser «{ruta.stem}»)")
                orden = datos.get("orden")
                if isinstance(orden, int) and not isinstance(orden, bool):
                    ordenes.setdefault(orden, []).append(ruta.name)
        errores += reportar(f"contenido/casos/{ruta.name}", problemas)
    for orden, archivos in sorted(ordenes.items()):
        if len(archivos) > 1:
            print(f"✗ contenido/casos: el orden {orden} se repite en {', '.join(archivos)}")
            errores += 1
    return len(rutas), errores


def main() -> int:
    schemas_dir, ejemplos_dir = RAIZ / "schemas", RAIZ / "ejemplos"
    if not schemas_dir.is_dir():
        print("contratos/schemas todavía no existe: nada que validar.")
        return 0
    errores = 0
    schemas = {}
    for ruta in sorted(schemas_dir.glob("*.schema.json")):
        schema = json.loads(ruta.read_text(encoding="utf-8"))
        validators.validator_for(schema).check_schema(schema)
        schemas[ruta.name.removesuffix(".schema.json")] = schema
    # Los schemas se citan entre sí con "$ref": "<nombre>.schema.json" (relativo a su $id).
    registro = Registry().with_resources((s["$id"], Resource.from_contents(s)) for s in schemas.values() if "$id" in s)
    for ruta in sorted(ejemplos_dir.glob("*.json")) if ejemplos_dir.is_dir() else []:
        nombre = ruta.name.split(".")[0]
        if nombre not in schemas:
            print(f"✗ {ruta.name}: falta contratos/schemas/{nombre}.schema.json")
            errores += 1
            continue
        errores += reportar(ruta.name, segun_schema(schemas[nombre], json.loads(ruta.read_text(encoding="utf-8")), registro))
    casos, errores_contenido = validar_contenido(schemas, registro)
    errores += errores_contenido
    print(f"{len(schemas)} schemas, {casos} casos, {errores} errores.")
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())

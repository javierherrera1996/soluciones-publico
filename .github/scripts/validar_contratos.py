"""Valida contratos/ y contenido/.

contratos/: cada schema es un JSON Schema válido y cada ejemplo cumple el suyo.
Regla de nombres: contratos/ejemplos/<nombre>.json o <nombre>.<variante>.json
se valida contra contratos/schemas/<nombre>.schema.json.

contenido/ (HAC-15): cada contenido/casos/<id>.json cumple caso_contenido, su "id" es <id>
y ningún "orden" se repite; contenido/rubrica.json cumple rubrica y no repite criterios.

contenido/preguntas/*.json: {"preguntas": [...]}; cada pregunta trae un "id" (como el de pregunta_admin)
y, sin el "id", cumple nueva_pregunta. Ningún id se repite entre todos los archivos. La "habilidad" es una de
las diez y el "grupo" es su dimensión (DIMENSION_DE_HABILIDAD, igual a la de api/app/db/modelos.py).

Lo que todavía no exista (contratos/schemas, contenido/casos, contenido/rubrica.json,
contenido/preguntas) no tiene nada que validar y sale en verde.
"""

import json
import pathlib
import sys

from jsonschema import validators
from referencing import Registry, Resource

REPO = pathlib.Path(__file__).resolve().parents[2]
RAIZ = REPO / "contratos"
CONTENIDO = REPO / "contenido"

# Las diez habilidades y su dimensión (SPEC §4, «Dos ejes»). En CI solo está jsonschema, así que va copiada aquí;
# api/tests/test_contenido_preguntas.py comprueba que sea igual a app.db.modelos.DIMENSION_DE_HABILIDAD.
DIMENSION_DE_HABILIDAD = {
    "protocolos_atencion": "tecnica",
    "atencion_diferencial": "tecnica",
    "gestion_peticiones": "tecnica",
    "lenguaje_claro": "tecnica",
    "empatia": "socioemocional",
    "manejo_conflicto": "socioemocional",
    "autocuidado": "socioemocional",
    "orientacion_ciudadania": "estrategica",
    "trabajo_equipo": "estrategica",
    "adaptacion_aprendizaje": "estrategica",
}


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


def validar_preguntas(schemas: dict, registro: Registry) -> tuple[int, int]:
    """Valida contenido/preguntas/*.json. Devuelve (preguntas, errores)."""
    carpeta = CONTENIDO / "preguntas"
    rutas = sorted(carpeta.glob("*.json")) if carpeta.is_dir() else []
    if rutas and not {"nueva_pregunta", "pregunta_admin"} <= set(schemas):
        print("✗ contenido/preguntas: faltan contratos/schemas/nueva_pregunta.schema.json o pregunta_admin.schema.json")
        return 0, 1
    schema_id = {"$schema": "https://json-schema.org/draft/2020-12/schema", **schemas["pregunta_admin"]["properties"]["id"]} if rutas else {}
    total, errores = 0, 0
    vistos: dict[str, str] = {}
    for ruta in rutas:
        problemas: list[str] = []
        datos = leer(ruta, problemas)
        lista = datos.get("preguntas") if isinstance(datos, dict) else None
        if datos is not None and (not isinstance(lista, list) or set(datos) != {"preguntas"}):
            problemas.append('debe ser {"preguntas": [...]}, sin otras claves')
            lista = None
        for n, pregunta in enumerate(lista or []):
            if not isinstance(pregunta, dict):
                problemas.append(f"preguntas/{n}: debe ser un objeto")
                continue
            total += 1
            pid = pregunta.get("id")
            etiqueta = f"preguntas/{n} ({pid})"
            if "id" not in pregunta:
                problemas.append(f"{etiqueta}: falta el id")
            else:
                problemas += [f"{etiqueta}: id: {p.removeprefix('(raíz): ')}" for p in segun_schema(schema_id, pid, registro)]
            if isinstance(pid, str):
                if pid in vistos:
                    problemas.append(f"{etiqueta}: el id ya está en {vistos[pid]}")
                vistos.setdefault(pid, ruta.name)
            sin_id = {k: v for k, v in pregunta.items() if k != "id"}
            problemas += [f"{etiqueta}: {p}" for p in segun_schema(schemas["nueva_pregunta"], sin_id, registro)]
            habilidad = pregunta.get("habilidad")
            if isinstance(habilidad, str):
                if habilidad not in DIMENSION_DE_HABILIDAD:
                    problemas.append(f"{etiqueta}: la habilidad «{habilidad}» no es una de las diez")
                elif pregunta.get("grupo") != DIMENSION_DE_HABILIDAD[habilidad]:
                    problemas.append(
                        f"{etiqueta}: el grupo debe ser «{DIMENSION_DE_HABILIDAD[habilidad]}», la dimensión de «{habilidad}»"
                    )
        errores += reportar(f"contenido/preguntas/{ruta.name}", problemas)
    return total, errores


def validar_traducelo(schemas: dict, registro: Registry) -> tuple[int, int]:
    """Valida contenido/juegos/traducelo_claro.json (agente S): cumple traducelo_contenido y no repite id ni orden.
    Devuelve (frases, errores)."""
    ruta = CONTENIDO / "juegos" / "traducelo_claro.json"
    if not ruta.is_file():
        return 0, 0
    if "traducelo_contenido" not in schemas:
        print("✗ contenido/juegos/traducelo_claro.json: falta contratos/schemas/traducelo_contenido.schema.json")
        return 0, 1
    problemas: list[str] = []
    datos = leer(ruta, problemas)
    frases = datos.get("frases") if isinstance(datos, dict) else None
    if datos is not None:
        problemas += segun_schema(schemas["traducelo_contenido"], datos, registro)
    lista = [f for f in frases if isinstance(f, dict)] if isinstance(frases, list) else []
    for campo in ("id", "orden"):
        valores = [f.get(campo) for f in lista]
        for repetido in sorted({v for v in valores if valores.count(v) > 1}, key=str):
            problemas.append(f"frases: el {campo} «{repetido}» está repetido")
    return len(lista), reportar("contenido/juegos/traducelo_claro.json", problemas)


PREFIJO_JUEGO = {"que_le_falto": "qlf-", "termometro": "term-", "la_fila": "fila-"}


def validar_juegos(schemas: dict, registro: Registry) -> tuple[int, int]:
    """Valida contenido/juegos/<juego>.json contra juego_<juego>_contenido (agente J). Las citas literales del
    Manual se verifican en las pruebas de la API y al cargar (api/scripts/cargar_juegos.py). Devuelve (casos, errores)."""
    carpeta = CONTENIDO / "juegos"
    total, errores, vistos = 0, 0, set()
    for ruta in [carpeta / f"{j}.json" for j in PREFIJO_JUEGO if (carpeta / f"{j}.json").is_file()]:
        problemas: list[str] = []
        juego = ruta.stem
        datos = leer(ruta, problemas)
        nombre = f"juego_{juego}_contenido"
        if datos is not None and nombre not in schemas:
            problemas.append(f"no hay contratos/schemas/{nombre}.schema.json")
        elif datos is not None:
            if datos.get("juego") != juego or not isinstance(datos.get("items"), list):
                problemas.append(f'tiene que ser {{"juego": "{juego}", "items": [...]}}')
            else:
                for item in datos["items"]:
                    total += 1
                    problemas += [f"{item.get('id')}: {p}" for p in segun_schema(schemas[nombre], item, registro)]
                    if not str(item.get("id", "")).startswith(PREFIJO_JUEGO[juego]):
                        problemas.append(f"{item.get('id')}: el id tiene que empezar por {PREFIJO_JUEGO[juego]}")
                    if item.get("id") in vistos:
                        problemas.append(f"{item.get('id')}: el id está repetido")
                    vistos.add(item.get("id"))
        errores += reportar(f"contenido/juegos/{ruta.name}", problemas)
    return total, errores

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
    preguntas, errores_preguntas = validar_preguntas(schemas, registro)
    errores += errores_preguntas
    errores += validar_traducelo(schemas, registro)[1]
    juegos, errores_juegos = validar_juegos(schemas, registro)
    errores += errores_juegos
    print(f"{juegos} casos de juegos sin IA.")
    print(f"{len(schemas)} schemas, {casos} casos, {preguntas} preguntas, {errores} errores.")
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())

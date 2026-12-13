"""Los casos de los juegos sin IA en `contenido/juegos/<juego>.json` y las reglas que tienen que cumplir para
cargarse (las usan `scripts/cargar_juegos.py` y las pruebas).

Formato de cada archivo: `{"juego": "<juego>", "items": [<juego_<juego>_contenido>, ...]}`.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from app.juegos.calificar import RespuestaInvalida, acotar, calificar_termometro, orden_correcto
from app.juegos.manual import RAIZ, Manual, citas_sin_verificar

CARPETA = RAIZ / "contenido" / "juegos"
ESQUEMAS = RAIZ / "contratos" / "schemas"
JUEGOS = ("que_le_falto", "termometro", "la_fila")
PREFIJO = {"que_le_falto": "qlf-", "termometro": "term-", "la_fila": "fila-"}


def validador(juego: str):
    from jsonschema import Draft202012Validator
    from referencing import Registry, Resource

    esquemas = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(ESQUEMAS.glob("*.schema.json"))]
    registro = Registry().with_resources((s["$id"], Resource.from_contents(s)) for s in esquemas if "$id" in s)
    esquema = json.loads((ESQUEMAS / f"juego_{juego}_contenido.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(esquema, registry=registro)


def _mejor_animo(item: Mapping[str, Any]) -> int:
    """El ánimo final eligiendo siempre la opción que más sube."""
    nodos = {n["id"]: n for n in item["nodos"]}
    actual, elegidas = nodos[item["inicio"]], []
    while not actual["fin"] and len(elegidas) < len(nodos):
        mejor = max(actual["opciones"], key=lambda o: o["efecto"])
        elegidas.append(mejor["id"])
        actual = nodos.get(mejor["va_a"], {"fin": True})
    return calificar_termometro(item, elegidas).detalle["animo_final"]


def reglas_termometro(item: Mapping[str, Any]) -> list[str]:
    errores = []
    nodos = {n["id"]: n for n in item["nodos"]}
    if len(nodos) != len(item["nodos"]):
        errores.append("hay nodos con el mismo id")
    if item["inicio"] not in nodos:
        return errores + ["'inicio' no es ningún nodo"]
    for n in item["nodos"]:
        if n["fin"] and n["opciones"]:
            errores.append(f"nodo {n['id']}: es final y tiene opciones")
        if not n["fin"]:
            if not 2 <= len(n["opciones"]) <= 3:
                errores.append(f"nodo {n['id']}: necesita 2 o 3 opciones")
            if not n.get("habilidad"):
                errores.append(f"nodo {n['id']}: le falta la habilidad")
            if len({o["id"] for o in n["opciones"]}) != len(n["opciones"]):
                errores.append(f"nodo {n['id']}: opciones con el mismo id")
            for o in n["opciones"]:
                if o["va_a"] not in nodos:
                    errores.append(f"nodo {n['id']}: va_a {o['va_a']!r} no existe")
    if errores:
        return errores
    vistos, pila = set(), [item["inicio"]]
    while pila:
        x = pila.pop()
        if x not in vistos:
            vistos.add(x)
            pila += [o["va_a"] for o in nodos[x]["opciones"]]
    if set(nodos) - vistos:
        errores.append(f"nodos a los que no se llega: {sorted(set(nodos) - vistos)}")
    if not any(nodos[x]["fin"] for x in vistos):
        errores.append("no se llega a ningún final")
    try:
        if _mejor_animo(item) < item["meta"]:
            errores.append("ni eligiendo siempre lo mejor se llega a la meta")
    except RespuestaInvalida as e:
        errores.append(f"el mejor camino no termina: {e}")
    if acotar(item["animo_inicial"]) >= item["meta"]:
        errores.append("el ánimo inicial ya está en la meta")
    return errores


def reglas_la_fila(item: Mapping[str, Any]) -> list[str]:
    errores = []
    personas = item["personas"]
    if len({p["id"] for p in personas}) != len(personas):
        errores.append("personas con el mismo id")
    if sorted(p["llegada"] for p in personas) != list(range(1, len(personas) + 1)):
        errores.append("el orden de llegada tiene que ir de 1 a n sin repetir")
    if not any(p["prioritaria"] for p in personas) or all(p["prioritaria"] for p in personas):
        errores.append("tiene que haber personas con y sin atención prioritaria")
    if not errores and orden_correcto(item) == [p["id"] for p in sorted(personas, key=lambda p: p["llegada"])]:
        errores.append("el orden correcto es el mismo de llegada: no hay nada que ordenar")
    return errores


def reglas_que_le_falto(item: Mapping[str, Any]) -> list[str]:
    errores = []
    opciones = item["opciones"]
    if len({o["id"] for o in opciones}) != len(opciones):
        errores.append("opciones con el mismo id")
    if all(o["falta"] for o in opciones):
        errores.append("todas las opciones faltan: tiene que haber distractores")
    return errores


REGLAS = {"que_le_falto": reglas_que_le_falto, "termometro": reglas_termometro, "la_fila": reglas_la_fila}


def revisar_item(juego: str, item: Mapping[str, Any], m: Manual, validar=None) -> list[str]:
    """Todo lo que impide cargar un ítem: el contrato, su prefijo, sus reglas y las citas literales del Manual."""
    validar = validar or validador(juego)
    errores = [f"{'/'.join(map(str, e.path)) or '(raíz)'}: {e.message}" for e in validar.iter_errors(item)]
    if errores:
        return errores
    if not item["id"].startswith(PREFIJO[juego]):
        errores.append(f"el id tiene que empezar por {PREFIJO[juego]!r}")
    errores += REGLAS[juego](item)
    errores += [f"cita que no está tal cual en el Manual: {t!r}" for t in citas_sin_verificar(item, m)]
    return errores


def leer(carpeta: Path, m: Manual) -> tuple[list[tuple[str, dict[str, Any]]], list[str]]:
    """Los ítems de `carpeta/<juego>.json` (los juegos que tengan archivo) y los errores de todos."""
    items: list[tuple[str, dict[str, Any]]] = []
    errores: list[str] = []
    for juego in JUEGOS:
        archivo = carpeta / f"{juego}.json"
        if not archivo.is_file():
            continue
        try:
            datos = json.loads(archivo.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            errores.append(f"{archivo.name}: no es un JSON válido ({e})")
            continue
        if datos.get("juego") != juego or not isinstance(datos.get("items"), list):
            errores.append(f"{archivo.name}: tiene que ser {{\"juego\": \"{juego}\", \"items\": [...]}}")
            continue
        validar = validador(juego)
        for item in datos["items"]:
            errores += [f"{item.get('id')}: {e}" for e in revisar_item(juego, item, m, validar)]
            items.append((juego, item))
    repetidos = sorted(i for i, n in Counter(it.get("id") for _, it in items).items() if n > 1)
    errores += [f"{i}: el id está repetido" for i in repetidos]
    return items, errores

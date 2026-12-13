"""Genera con Claude los casos de ¿Qué le faltó?, Termómetro y La fila (adaptación de
`docs/contexto/juegos/generar_casos.py` y `revisar_casos.py` a los contratos `juego_*_contenido`).

No es parte de la API: se corre a mano, una vez, y el resultado se revisa y se guarda en `contenido/juegos/`.

    cd api
    env -u ANTHROPIC_API_KEY .venv/bin/python -m app.juegos.generar --salida /ruta/temporal

Lee la llave de `~/.config/soluciones/anthropic_key` (nunca la del entorno) y no la imprime.

Cómo se cuida la calidad:
- Las semillas son ficticias (`docs/contexto/juegos/semillas_casos.jsonl`; las de La fila están aquí). Al modelo
  no va ningún dato personal: solo el tema general, el canal y las citas del Manual.
- Las citas no las escribe el modelo: elige claves de un catálogo de citas literales del índice del Manual
  (`entrada#n`), y el ítem se arma con el texto exacto. Después se verifican todas con `app/preguntas/citas.py`.
- Las ramas del Termómetro, los ids, la prioridad de cada persona de La fila y su cita salen de reglas fijas,
  no del modelo.
- Cada ítem pasa el contrato, reglas de forma (palabras, «usted», datos que parezcan reales) y una revisión de
  Claude por lotes. Lo que no pasa se genera una vez más con lo que objetó la revisión, y si tampoco pasa se
  descarta: mejor menos ítems que ítems malos.

Cómo se hizo el contenido de diciembre de 2026: con 52 semillas, 99 llamadas (generación, revisión y reintento)
y una revisión muy exigente, pasaron 4 casos. Los demás se corrigieron a mano a partir de los borradores y de lo
que objetó la revisión (llevan `"modelo": "claude-sonnet-5-5, corregido a mano"`), se verificaron con las mismas
reglas y pasaron una última revisión de Claude. Las reglas que más fallaron ya están en las instrucciones de abajo.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import threading
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from app.juegos.manual import RAIZ, Manual, citas_sin_verificar, manual

MODELO = "claude-sonnet-5-5"
LLAVE = Path("~/.config/soluciones/anthropic_key").expanduser()
SEMILLAS = RAIZ / "docs" / "contexto" / "juegos" / "semillas_casos.jsonl"
ESQUEMAS = RAIZ / "contratos" / "schemas"
HABILIDADES = ["protocolos_atencion", "atencion_diferencial", "gestion_peticiones", "lenguaje_claro", "empatia",
               "manejo_conflicto", "autocuidado", "orientacion_ciudadania", "trabajo_equipo", "adaptacion_aprendizaje"]

# Semillas elegidas: dos por cada combinación de criterio y canal, y un Termómetro por protocolo (dos en los más
# comunes). qlf-004 y term-001 no se generan: están escritos a mano (contratos/ejemplos).
SEMILLAS_QLF = [f"s-qlf-{n:03d}" for n in (1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21,
                                           22, 23, 24, 25)]
SEMILLAS_TERM = [f"s-term-{n:03d}" for n in (2, 3, 4, 5, 8, 10, 11, 12, 17, 20, 21, 24, 25, 28, 29, 32, 36, 44)]

# ¿Qué le faltó? ----------------------------------------------------------------------------------

# Cada elemento que se puede tocar: (criterio de la rúbrica o None si es de protocolo, habilidad, qué es).
ELEMENTOS = {
    "saludo": (None, "protocolos_atencion", "saluda y se presenta"),
    "nombre_entidad": (None, "protocolos_atencion", "dice el nombre de la entidad o del punto de atención"),
    "despedida": (None, "protocolos_atencion", "se despide y pregunta si necesita algo más"),
    "empatia": ("empatia", "empatia", "reconoce cómo se siente la persona"),
    "claridad": ("claridad", "lenguaje_claro", "usa frases cortas, sin jerga ni siglas"),
    "solucion": ("solucion", "orientacion_ciudadania", "da un paso concreto que la persona puede hacer"),
    "documento": ("solucion", "orientacion_ciudadania", "dice qué documento o requisito necesita"),
    "remision": ("solucion", "orientacion_ciudadania", "dice a qué entidad debe ir si no es competencia de esta"),
    "plazo": ("plazo", "gestion_peticiones", "dice cuándo le responden"),
    "medio_respuesta": ("plazo", "gestion_peticiones", "dice por dónde le llega la respuesta"),
    "radicado": (None, "gestion_peticiones", "da el número de radicado para hacer seguimiento"),
}
FALTA_POR_CRITERIO = {"empatia": "empatia", "claridad": "claridad", "solucion": "solucion", "plazo": "plazo"}
CATALOGO_QLF = [
    "II-presencial-trato#1", "II-telefonico#2", "II-telefonico#3", "II-telefonico#11", "II-virtual#2",
    "II-virtual#9", "II-virtual#10", "II-no-resuelto-inmediato#0", "II-no-resuelto-inmediato#1", "II-radicado#2",
    "II-radicado#4", "I-lenguaje-claro-redaccion#0", "I-lenguaje-claro-redaccion#1", "I-lenguaje-claro-redaccion#2",
    "I-competencia-empatia#0", "II-no-competencia#0", "II-no-competencia#2", "II-telefonico-pautas#10",
]

# Termómetro ---------------------------------------------------------------------------------------

NODOS = ("t1", "t2-mejor", "t2-peor", "t3-mejor", "t3-peor")
FINES = ("fin-bien", "fin-mal")
SIGUIENTE = {"t1": ("t2-mejor", "t2-peor"), "t2-mejor": ("t3-mejor", "t3-peor"), "t2-peor": ("t3-mejor", "t3-peor"),
             "t3-mejor": ("fin-bien", "fin-mal"), "t3-peor": ("fin-bien", "fin-mal")}
RANGO_EFECTO = {"buena": (15, 30), "mala": (-30, -15), "tibia": (-5, 5)}
ANIMO_INICIAL = {"muy alterado": 15, "angustiado": 25, "molesto": 30, "preocupado": 40}
META = 70
CATALOGO_TERM = ["III-2.7#0", "III-2.7#1", "III-2.7#2", "III-2.7#3", "III-2.7#4", "III-2.7#5", "III-2.7#6",
                 "III-2.7#7", "III-2.7-contencion#1", "III-2.7-contencion#2", "III-2.7-contencion#3",
                 "III-2.7-contencion#4", "III-2.7-contencion#5", "III-2.7-contencion#6", "I-competencia-empatia#0",
                 "II-no-resuelto-inmediato#0", "II-presencial-trato#5", "II-presencial-trato#6",
                 "II-presencial-trato#7", "II-presencial-trato#9"]

# La fila ------------------------------------------------------------------------------------------

LLEGADA = "Igualmente, se realiza la asignación del turno regular de acuerdo con el trámite requerido y el orden de llegada"
# grupo: (prioritaria, (capítulo, página, frase literal) o clave del índice, qué es)
GRUPOS: dict[str, tuple[bool, Any, str]] = {
    "gestante": (True, "II-turnos-prioritarios#3", "mujer embarazada, lactante o con un bebé o niño de primera infancia"),
    "nna": (True, ("II", 9, "Niños, niñas, adolescentes."), "niña, niño o adolescente que hace un trámite"),
    "habitante_calle": (True, ("II", 9, "Persona habitante de calle."), "persona habitante de calle"),
    "fuerza_publica_uniforme": (True, ("II", 9, "las entidades del Distrito brindarán atención preferencial y prioritaria al personal uniformado de la fuerza pública que, portando el uniforme, adelante trámites o presente solicitudes"), "integrante de la fuerza pública con el uniforme puesto"),
    "veterano": (True, "III-1.5#2", "veterano de la Fuerza Pública que muestra su certificado de veterano vigente"),
    "veterano_sin_certificado": (False, "III-1.5#4", "dice que es veterano de la Fuerza Pública, pero no tiene el certificado y no hace parte de otro grupo prioritario"),
    "proteccion_personal": (True, "III-1.6#1", "persona con protección personal (escoltas)"),
    "animal_asistencia": (True, "III-1.7#3", "persona con su perro de asistencia"),
    "migrante": (True, ("II", 10, "Población migrante, refugiada y retornada."), "persona migrante, refugiada o retornada"),
    "persona_mayor": (True, ("II", 10, "Personas mayores."), "persona mayor"),
    "discapacidad": (True, ("II", 10, "Personas con discapacidad."), "persona con discapacidad (por ejemplo, en silla de ruedas, con bastón guía o sorda)"),
    "talla_baja": (True, ("III", 28, "También se incluye a las personas de talla baja, conforme a la Ley 1275 de 2009."), "persona de talla baja"),
    "victima": (True, ("II", 10, "Personas víctimas del conflicto armado."), "persona víctima del conflicto armado que lo cuenta al pedir el turno"),
    "cuidador": (True, "II-turnos-prioritarios#7", "cuidadora o cuidador de una persona mayor o con discapacidad"),
    "regular": (False, ("II", 9, LLEGADA), "persona sin ninguna condición de atención prioritaria"),
    "regular_afan": (False, ("II", 9, LLEGADA), "persona sin condición prioritaria que tiene afán o pide pasar primero"),
    "regular_conocido": (False, ("II", 9, LLEGADA), "persona sin condición prioritaria que dice conocer a alguien de la entidad"),
}
REGLA_FILA = "Primero, las personas con atención prioritaria. Después, el turno regular por orden de llegada."
# Las semillas de La fila (ficticias): el lugar, el canal de la escena y quién llega, en orden de llegada.
SEMILLAS_FILA = [
    {"id": "fila-002", "lugar": "un SuperCADE un martes a media mañana", "llegan": ["regular", "persona_mayor", "regular_afan", "gestante", "regular"]},
    {"id": "fila-003", "lugar": "un punto de atención de una alcaldía local", "llegan": ["regular_conocido", "discapacidad", "regular", "nna", "regular"]},
    {"id": "fila-004", "lugar": "un CADE a la hora de abrir", "llegan": ["veterano_sin_certificado", "regular", "migrante", "regular_afan"]},
    {"id": "fila-005", "lugar": "un SuperCADE un viernes por la tarde", "llegan": ["regular", "cuidador", "regular", "animal_asistencia", "regular_afan", "persona_mayor"]},
    {"id": "fila-006", "lugar": "una oficina de atención a la ciudadanía", "llegan": ["regular_afan", "talla_baja", "regular", "fuerza_publica_uniforme", "regular"]},
    {"id": "fila-007", "lugar": "un punto de atención de una secretaría", "llegan": ["regular", "habitante_calle", "regular_conocido", "gestante", "regular"]},
    {"id": "fila-008", "lugar": "un CADE un lunes temprano", "llegan": ["veterano", "regular", "regular_afan", "victima", "regular"]},
    {"id": "fila-009", "lugar": "un SuperCADE al mediodía", "llegan": ["regular", "regular_conocido", "proteccion_personal", "regular", "discapacidad"]},
    {"id": "fila-010", "lugar": "un punto de atención de una alcaldía local un sábado", "llegan": ["gestante", "regular", "veterano_sin_certificado", "persona_mayor", "regular_afan", "regular"]},
    {"id": "fila-011", "lugar": "una ventanilla de radicación", "llegan": ["regular_afan", "regular", "migrante", "regular", "cuidador"]},
]

SISTEMA = """Eres guionista de casos de práctica para Cuidadores Play, una app donde las servidoras y los
servidores de atención a la ciudadanía de Bogotá practican con juegos cortos basados en el Manual de Servicio
a la Ciudadanía V3 de la Alcaldía. Recibes UNA semilla y devuelves UN caso en el formato pedido.

Reglas que no se rompen:
1. Todo es ficticio. Nada de nombres completos, cédulas, teléfonos, correos, direcciones ni números de radicado
   reales o que lo parezcan. Si hace falta un nombre, solo un nombre de pila común.
2. No presentes como oficial un trámite, requisito, costo o plazo de una entidad real. Usa trámites genéricos
   («el certificado», «el formulario», «la ventanilla 4») y compromisos concretos pero ficticios.
3. Lo que hace bien el servidor sigue las citas del Manual que te doy y no contradice ninguna.
4. Las citas las eliges SOLO por su clave, de la lista «Citas disponibles». Elige las que de verdad respaldan
   lo que dice el caso. No copies ni inventes texto del Manual.
5. El ciudadano habla en primera persona, como se habla en Bogotá, sin groserías fuertes. El servidor trata
   siempre de «usted». Frases cortas y claras.
6. Respeta a cada población: sin estereotipos ni burlas; usa los términos que el Manual recomienda («persona
   mayor», «persona con discapacidad», «persona habitante de calle») y nunca los que pide evitar.
7. Español de Colombia, claro, con tono cercano. Nada de textos de la OMS ni de otras fuentes.
8. Si algo de la semilla no encaja, entrega el mejor caso posible y cuéntalo en "notas"."""

REVISOR = """Eres revisora de contenido de Cuidadores Play. Te doy varios casos de un juego de práctica para
servidoras y servidores de atención a la ciudadanía de Bogotá, con las citas del Manual de Servicio a la
Ciudadanía V3 que los respaldan. Apruebas un caso solo si cumple TODO esto:
1. Lo que el caso presenta como correcto está de acuerdo con las citas del Manual que trae, y las citas sí
   respaldan lo que dice (no son de otro tema).
2. Es coherente: en ¿Qué le faltó?, lo que está marcado "falta": true de verdad no aparece en la respuesta del
   colega y lo marcado "falta": false sí aparece; la respuesta mejorada agrega lo que faltaba. En el Termómetro,
   la opción que más sube el ánimo es la que sigue el Manual y las que lo bajan usan algo que el Manual pide
   evitar o se quedan cortas; las retroalimentaciones explican bien por qué. En La fila, cada descripción deja
   reconocer si la persona tiene atención prioritaria y el motivo es correcto.
3. Español claro, con «usted» de parte del servidor, sin estereotipos ni términos que el Manual pide evitar.
4. Nada parece un dato real (nombres completos, documentos, teléfonos, direcciones, radicados) ni presenta como
   oficial un trámite, costo o plazo de una entidad real.
Ten en cuenta las convenciones de los juegos, que no son errores:
- En el Termómetro, la cita de una opción mala o tibia es la regla que esa opción incumple o le faltó cumplir,
  y la retro lo explica. A los nodos t2-peor y t3-peor se llega por la opción mala o por la tibia.
- Los compromisos concretos y ficticios del servidor sobre lo que él mismo hace («le aviso mañana por esta
  línea», «le respondemos a su correo antes del viernes») son deseables, no plazos oficiales inventados.
- En La fila, la prioridad de cada persona y su cita ya vienen fijas por regla: revisa que la descripción y el
  motivo correspondan a esa regla y sean respetuosos.
Sé exigente con lo que importa (que enseñe algo correcto del Manual, que sea coherente y respetuoso): si dudas,
no lo apruebes y di por qué en una frase."""


# Utilidades -------------------------------------------------------------------------------------

def _clave(entrada: str, i: int) -> str:
    return f"{entrada}#{i}"


def _de_clave(clave: str) -> tuple[str, int]:
    entrada, i = clave.rsplit("#", 1)
    return entrada, int(i)


def catalogo(m: Manual, claves: list[str]) -> list[dict[str, Any]]:
    """Las citas disponibles (sin normas, que solo nombran leyes), sin repetir, con su clave."""
    vistas, salida = set(), []
    for k in claves:
        if k in vistas:
            continue
        entrada, i = _de_clave(k)
        citas = m.entradas.get(entrada, [])
        if i >= len(citas) or citas[i]["clase"] == "norma":
            continue
        vistas.add(k)
        c = citas[i]
        salida.append({"clave": k, "capitulo": c["capitulo"], "pagina": c["impresa"], "texto": c["texto"]})
    return salida


def _texto_catalogo(cat: list[dict[str, Any]]) -> str:
    return "\n".join(f"- {c['clave']} (capítulo {c['capitulo']}, página {c['pagina']}): {c['texto']}" for c in cat)


def palabras(s: str) -> int:
    return len(re.findall(r"\w+", s or ""))


PRIVADO = [
    (r"[\w.+-]+@[\w-]+\.[\w.]+", "correo"),
    (r"\d[\d .-]{6,}\d", "número largo (teléfono o documento)"),
    (r"(?i)\b(c[ée]dula|c\.c\.)\s*(n[°º.o]*\s*)?\d", "número de cédula"),
    (r"(?i)\b(calle|carrera|cra|kr|cl|avenida|av\.?|diagonal|transversal)\s*\d+\s*(#|n[°º.o])", "dirección"),
]
TUTEO = re.compile(r"(?i)\b(tú|tienes|puedes|quieres|debes|necesitas|vienes|estás|cuéntame|dime|tranquilízate)\b")


def _textos(x: Any):
    if isinstance(x, dict):
        for v in x.values():
            yield from _textos(v)
    elif isinstance(x, list):
        for v in x:
            yield from _textos(v)
    elif isinstance(x, str):
        yield x


def problemas_de_forma(juego: str, item: Mapping[str, Any], m: Manual) -> list[str]:
    """Reglas de `revisar_casos.py` y las citas verificadas. Vacía si el ítem pasa."""
    import jsonschema
    from referencing import Registry, Resource

    recursos = {p.name: Resource.from_contents(json.loads(p.read_text(encoding="utf-8")))
                for p in ESQUEMAS.glob("*.schema.json")}
    registro = Registry().with_resources(recursos.items())
    esquema = json.loads((ESQUEMAS / f"juego_{juego}_contenido.schema.json").read_text(encoding="utf-8"))
    errores = [e.message[:120] for e in jsonschema.Draft202012Validator(esquema, registry=registro).iter_errors(item)]
    errores += [f"cita sin verificar: {t}" for t in citas_sin_verificar(item, m)]
    for t in _textos({k: v for k, v in item.items() if k != "fuentes"}):
        for patron, nombre in PRIVADO:
            if re.search(patron, t) and "Ley" not in t:
                errores.append(f"posible dato real ({nombre}): {t[:60]!r}")
    if juego == "que_le_falto":
        for k in ("respuesta_colega", "respuesta_mejorada"):
            if palabras(item[k]) > 70:
                errores.append(f"{k} pasa de 70 palabras")
            if TUTEO.search(item[k]):
                errores.append(f"{k} parece tutear")
    if juego == "termometro":
        for n in item["nodos"]:
            if palabras(n["ciudadano"]) > 45:
                errores.append(f"nodo {n['id']}: el ciudadano habla más de 45 palabras")
            for o in n["opciones"]:
                if TUTEO.search(o["texto"]):
                    errores.append(f"nodo {n['id']}: una opción parece tutear")
    return errores


# Armar los ítems con lo que devuelve el modelo ---------------------------------------------------

def _fuente(m: Manual, clave: str) -> dict[str, Any]:
    """La fuente de una clave `entrada#n`. Las claves no van como enum en el formato de salida (la gramática
    queda muy grande), así que aquí se rechaza cualquier clave que no exista o que sea una norma."""
    entrada, i = _de_clave(clave.strip())
    citas = m.entradas.get(entrada)
    if not citas or not 0 <= i < len(citas) or citas[i]["clase"] == "norma":
        raise ValueError(f"cita desconocida: {clave!r}")
    return m.fuente(entrada, i)


def armar_que_le_falto(semilla: Mapping[str, Any], salida: Mapping[str, Any], m: Manual) -> dict[str, Any]:
    item_id = "qlf-" + semilla["semilla_id"].split("-")[-1]
    elementos = [o["elemento"] for o in salida["opciones"]]
    if len(set(elementos)) != len(elementos):
        raise ValueError("opciones con el mismo elemento")
    pedido = FALTA_POR_CRITERIO[semilla["criterio_que_falta"]]
    if not any(o["elemento"] == pedido and o["falta"] for o in salida["opciones"]):
        raise ValueError(f"no falta el elemento pedido ({pedido})")
    if sum(1 for o in salida["opciones"] if not o["falta"]) < 2:
        raise ValueError("hacen falta al menos dos distractores")
    opciones = []
    for o in salida["opciones"]:
        criterio, habilidad, _ = ELEMENTOS[o["elemento"]]
        opciones.append({"id": o["elemento"].replace("_", "-"), "texto": o["texto"].strip(), "falta": bool(o["falta"]),
                         "criterio": criterio, "habilidad": habilidad})
    random.Random(item_id).shuffle(opciones)
    habilidades = list(dict.fromkeys([*semilla.get("habilidades", []), *(o["habilidad"] for o in opciones if o["falta"]),
                                      *(o["habilidad"] for o in opciones)]))[:6]
    return {
        "id": item_id,
        "titulo": salida["titulo"].strip(),
        "canal": semilla["canal"],
        "habilidades": habilidades,
        "enunciado": salida["enunciado"].strip(),
        "respuesta_colega": salida["respuesta_colega"].strip(),
        "opciones": opciones,
        "explicacion": salida["explicacion"].strip(),
        "respuesta_mejorada": salida["respuesta_mejorada"].strip(),
        "fuentes": [_fuente(m, k) for k in dict.fromkeys(salida["citas"])][:3],
        "dificultad_b": float(semilla.get("dificultad_b", 0.0)),
        "estado": "aprobado",
        "ficticio": True,
        "semilla_id": semilla["semilla_id"],
        "modelo": MODELO,
    }


def armar_termometro(semilla: Mapping[str, Any], salida: Mapping[str, Any], m: Manual) -> dict[str, Any]:
    item_id = "term-" + semilla["semilla_id"].split("-")[-1]
    animo = ANIMO_INICIAL.get(semilla["perfil"]["animo"], 30)
    rng = random.Random(item_id)
    del_modelo = {n["id"]: n for n in salida["nodos"]}
    if set(del_modelo) != {*NODOS, *FINES}:
        raise ValueError(f"faltan nodos: {sorted({*NODOS, *FINES} - set(del_modelo))}")
    nodos = []
    for nid in NODOS:
        n = del_modelo[nid]
        por_tipo = {o["tipo"]: o for o in n["opciones"]}
        if len(n["opciones"]) != 3 or set(por_tipo) != {"buena", "mala", "tibia"}:
            raise ValueError(f"nodo {nid}: necesita una opción buena, una mala y una tibia")
        if n["habilidad"] == "ninguna":
            raise ValueError(f"nodo {nid}: sin habilidad")
        mejor, peor = SIGUIENTE[nid]
        opciones = []
        for tipo, letra in zip(("buena", "mala", "tibia"), ("a", "b", "c"), strict=True):
            o = por_tipo[tipo]
            bajo, alto = RANGO_EFECTO[tipo]
            opciones.append({"id": letra, "texto": o["texto"].strip(), "efecto": max(bajo, min(alto, int(o["efecto"]))),
                             "va_a": mejor if tipo == "buena" else peor, "retro": o["retro"].strip(),
                             "fuente": _fuente(m, o["cita"])})
        rng.shuffle(opciones)
        nodos.append({"id": nid, "ciudadano": n["ciudadano"].strip(), "fin": False, "habilidad": n["habilidad"],
                      "opciones": opciones})
    for nid in FINES:
        nodos.append({"id": nid, "ciudadano": del_modelo[nid]["ciudadano"].strip(), "fin": True,
                      "habilidad": None, "opciones": []})
    # Que se pueda ganar: el mejor camino llega a la meta (si no, se suben las buenas hasta +30).
    por_id = {n["id"]: n for n in nodos}
    camino = ["t1", "t2-mejor", "t3-mejor"]
    falta = META - animo - sum(max(o["efecto"] for o in por_id[c]["opciones"]) for c in camino)
    for c in camino:
        if falta <= 0:
            break
        buena = max(por_id[c]["opciones"], key=lambda o: o["efecto"])
        sube = min(30 - buena["efecto"], falta)
        buena["efecto"] += sube
        falta -= sube
    if falta > 0:
        raise ValueError("el mejor camino no llega a la meta")
    habilidades = list(dict.fromkeys(n["habilidad"] for n in nodos if n["habilidad"]))
    return {
        "id": item_id,
        "titulo": salida["titulo"].strip(),
        "canal": semilla["canal"],
        "perfil": dict(semilla["perfil"]),
        "habilidades": habilidades,
        "animo_inicial": animo,
        "meta": META,
        "inicio": "t1",
        "nodos": nodos,
        "fuentes": [_fuente(m, k) for k in dict.fromkeys(salida["citas"])][:3],
        "dificultad_b": float(semilla.get("dificultad_b", 0.0)),
        "estado": "aprobado",
        "ficticio": True,
        "semilla_id": semilla["semilla_id"],
        "modelo": MODELO,
    }


def fuente_de_grupo(m: Manual, grupo: str) -> dict[str, Any]:
    origen = GRUPOS[grupo][1]
    if isinstance(origen, str):
        return _fuente(m, origen)
    capitulo, pagina, texto = origen
    entrada = "II-turnos-prioritarios" if capitulo == "II" else None
    return m.fuente_de_pagina(capitulo, pagina, texto, entrada)


def armar_la_fila(semilla: Mapping[str, Any], salida: Mapping[str, Any], m: Manual) -> dict[str, Any]:
    llegan = semilla["llegan"]
    personas_modelo = salida["personas"]
    if len(personas_modelo) != len(llegan):
        raise ValueError("no vienen todas las personas")
    personas, ids = [], set()
    for llegada, (grupo, p) in enumerate(zip(llegan, personas_modelo, strict=True), 1):
        prioritaria = GRUPOS[grupo][0]
        pid = re.sub(r"[^a-z0-9]+", "-", p["id_corto"].lower()).strip("-")[:20] or f"p{llegada}"
        if pid in ids:
            pid = f"{pid}-{llegada}"
        ids.add(pid)
        personas.append({
            "id": pid, "emoji": p["emoji"].strip()[:16], "descripcion": p["descripcion"].strip(),
            "dice": (p.get("dice") or "").strip() or None, "llegada": llegada, "prioritaria": prioritaria,
            "motivo": p["motivo"].strip(), "fuente": fuente_de_grupo(m, grupo),
            "habilidad": "atencion_diferencial" if prioritaria else "protocolos_atencion",
        })
    trampas = sum(1 for g in llegan if g in ("veterano_sin_certificado", "regular_conocido", "regular_afan"))
    return {
        "id": semilla["id"],
        "titulo": salida["titulo"].strip(),
        "contexto": salida["contexto"].strip(),
        "habilidades": ["atencion_diferencial", "protocolos_atencion"],
        "personas": personas,
        "regla": REGLA_FILA,
        "fuentes": [m.fuente("II-turnos-prioritarios", 2), fuente_de_grupo(m, "regular")],
        "dificultad_b": round(-1.0 + 0.4 * trampas + 0.2 * (len(llegan) - 4), 1),
        "estado": "aprobado",
        "ficticio": True,
        "semilla_id": None,
        "modelo": MODELO,
    }


# Formatos de salida del modelo (salida estructurada) --------------------------------------------

def _obj(props: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


TXT = {"type": "string"}


def formato_que_le_falto(claves: list[str]) -> dict[str, Any]:
    return _obj({
        "titulo": TXT, "enunciado": TXT, "respuesta_colega": TXT,
        "opciones": {"type": "array", "items": _obj({"elemento": {"enum": list(ELEMENTOS)}, "texto": TXT,
                                                     "falta": {"type": "boolean"}})},
        "explicacion": TXT, "respuesta_mejorada": TXT,
        "citas": {"type": "array", "items": TXT}, "notas": TXT,
    })


def formato_termometro(claves: list[str], habilidades: list[str]) -> dict[str, Any]:
    """Nodos y opciones como listas (con `id` y `tipo`), no como objetos fijos: así la gramática de la salida
    estructurada queda pequeña. `armar_termometro` revisa que estén los 7 nodos y las 3 opciones de cada uno."""
    opcion = _obj({"tipo": {"enum": ["buena", "mala", "tibia"]}, "texto": TXT, "efecto": {"type": "integer"},
                   "retro": TXT, "cita": TXT})
    nodo = _obj({"id": {"enum": [*NODOS, *FINES]}, "ciudadano": TXT, "habilidad": {"enum": [*habilidades, "ninguna"]},
                 "opciones": {"type": "array", "items": opcion}})
    return _obj({"titulo": TXT, "nodos": {"type": "array", "items": nodo},
                 "citas": {"type": "array", "items": TXT}, "notas": TXT})


def formato_la_fila() -> dict[str, Any]:
    persona = _obj({"id_corto": TXT, "emoji": TXT, "descripcion": TXT, "dice": {"type": ["string", "null"]},
                    "motivo": TXT})
    return _obj({"titulo": TXT, "contexto": TXT, "personas": {"type": "array", "items": persona}, "notas": TXT})


def formato_revision() -> dict[str, Any]:
    return _obj({"revisiones": {"type": "array", "items": _obj({
        "id": TXT, "aprobado": {"type": "boolean"}, "problemas": {"type": "array", "items": TXT}})}})


# Mensajes ----------------------------------------------------------------------------------------

def mensaje_que_le_falto(semilla: Mapping[str, Any], cat: list[dict[str, Any]]) -> str:
    pedido = FALTA_POR_CRITERIO[semilla["criterio_que_falta"]]
    elementos = "\n".join(f"- {k}: {d}" for k, (_, _, d) in ELEMENTOS.items())
    return f"""Juego: ¿Qué le faltó? El jugador lee lo que dijo un ciudadano y la respuesta de un colega ficticio, y
toca lo que le faltó a esa respuesta.

Semilla:
- canal: {semilla['canal']} (ventanilla = presencial; telefono = llamada; digital = chat o correo)
- tema de fondo (solo para que suene real): {semilla['tema']['tema']}
- lo que tiene que faltar del todo: el elemento «{pedido}»

Elementos que se pueden tocar:
{elementos}

Escribe:
- "titulo": corto, sin nombres.
- "enunciado": lo que dice el ciudadano, en primera persona, de 1 a 3 frases.
- "respuesta_colega": máximo 60 palabras, de «usted». Hace bien todo lo demás, pero le falta del todo «{pedido}».
  Puede faltarle un elemento más, como mucho. Sin números de radicado ni códigos (si da el radicado, «le doy el
  número de radicado»), sin «días hábiles» ni plazos que parezcan oficiales: si da un plazo, que sea un compromiso
  propio y ficticio («le respondemos a su correo antes del viernes»).
- "opciones": de 4 a 6, cada una un elemento distinto de la lista, con un "texto" corto para tocar (máximo 6
  palabras, por ejemplo «Cuándo le responden»). Las que de verdad faltan llevan "falta": true (al menos «{pedido}»);
  las demás son cosas que la respuesta SÍ tiene y se reconocen al leerla ("falta": false), y tiene que haber al
  menos dos. Un elemento que no está y no hace falta no va como opción.
- "explicacion": una o dos frases: qué faltó y qué dice el Manual.
- "respuesta_mejorada": la misma respuesta con lo que faltaba, máximo 70 palabras, de «usted».
- "citas": de 1 a 3 claves que respaldan lo que faltaba.

Citas disponibles:
{_texto_catalogo(cat)}"""


def mensaje_termometro(semilla: Mapping[str, Any], cat: list[dict[str, Any]], habilidades: list[str]) -> str:
    p = semilla["protocolo"]
    return f"""Juego: Termómetro del ciudadano. Una conversación corta con un ciudadano cuyo ánimo va de 0 (furioso)
a 100 (tranquilo). En cada turno el jugador elige una de tres respuestas y el ánimo sube o baja.

Semilla:
- canal: {semilla['canal']}
- ánimo del ciudadano al llegar: {semilla['perfil']['animo']} (prisa {semilla['perfil'].get('prisa')})
- tema de fondo (solo para que suene real): {semilla['tema']['tema']}
- protocolo del Manual: {p['titulo']}. {p.get('resumen', '')}

El árbol es fijo: t1 → (t2-mejor si eligió la buena; t2-peor si no) → (t3-mejor si eligió la buena; t3-peor si
no) → (fin-bien si eligió la buena en t3; fin-mal si no). Escribe cada nodo como sigue de lo que pasó antes:
t2-mejor y t3-mejor reaccionan a una buena respuesta. A t2-peor y t3-peor se llega tanto por la mala como por la
tibia: escríbelos para que sirvan en los dos casos (la persona sigue molesta porque no se sintió escuchada) y que
ninguna opción de esos nodos hable de lo que dijo antes el servidor (nada de «disculpe cómo la traté»).
"nodos" lleva los 7: t1, t2-mejor, t2-peor, t3-mejor, t3-peor, fin-bien y fin-mal ("id"). En cada uno:
- "ciudadano": lo que dice en ese turno, máximo 35 palabras.
- "habilidad": la que entrena la decisión de ese turno, de la lista ("ninguna" solo en los finales).
- "opciones": tres, una de cada "tipo". "buena" sigue el Manual (efecto de +15 a +30); "mala" hace algo que el Manual pide evitar
  (efecto de -15 a -30); "tibia" no está mal del todo pero se queda corta (efecto de -5 a +5). Cada una con
  "texto" (lo que dice el servidor, máximo 35 palabras, de «usted»), "retro" (una frase: por qué sube o baja) y
  "cita" (la clave de la cita del Manual que lo respalda; en la mala, la que pide evitar eso, si la hay).
  Las tres opciones deben tener largos parecidos, para que la buena no se note solo por ser la más larga.
  La "cita" respalda exactamente lo que hace esa opción: en la buena, la regla que sigue; en la mala, la regla que
  rompe; en la tibia, la regla que le faltó cumplir. Elige citas que apliquen al canal ({semilla['canal']}).
  El servidor no promete resultados que dependen de otras áreas (devolver algo, aprobar un permiso); sí se
  compromete con lo que él mismo hace (registrar, averiguar, avisar por un medio y en un momento ficticios).
- fin-bien y fin-mal: lo último que dice el ciudadano, con "opciones": [].
- "citas": de 1 a 3 claves con las reglas más importantes del caso.

Citas disponibles:
{_texto_catalogo(cat)}

Habilidades posibles: {', '.join(habilidades)}"""


def mensaje_la_fila(semilla: Mapping[str, Any]) -> str:
    lineas = "\n".join(f"{i}. {GRUPOS[g][2]} — {'TIENE atención prioritaria' if GRUPOS[g][0] else 'va en el turno regular'}"
                       for i, g in enumerate(semilla["llegan"], 1))
    return f"""Juego: La fila. El jugador asigna los turnos en {semilla['lugar']} y ordena a las personas que llegaron:
primero las que tienen atención prioritaria según el Manual y después el turno regular por orden de llegada.

Llegan, en este orden:
{lineas}

Escribe:
- "titulo": corto (por ejemplo «Martes a media mañana»).
- "contexto": 1 o 2 frases: dónde y a qué hora, y que usted asigna los turnos.
- "personas": una por cada línea, en el mismo orden, con:
  - "id_corto": una o dos palabras en minúscula, sin tildes (por ejemplo «senora-baston»).
  - "emoji": un solo emoji que la represente sin estereotipos.
  - "descripcion": quién es como lo ve quien asigna turnos, máximo 20 palabras, sin nombres. Que se pueda
    reconocer su situación sin decir la respuesta (no escribas «tiene prioridad»).
  - "dice": lo que le dice a quien asigna turnos (máximo 20 palabras), o null.
  - "motivo": una frase que explica por qué tiene o no atención prioritaria según el Manual.
No inventes condiciones distintas a las de la lista."""


# Llamadas ----------------------------------------------------------------------------------------

def cliente():
    import anthropic

    return anthropic.Anthropic(api_key=LLAVE.read_text(encoding="utf-8").strip())


def llamar(cli: Any, sistema: str, mensaje: str, formato: dict[str, Any], max_tokens: int = 12000) -> dict[str, Any]:
    r = cli.beta.messages.create(
        model=MODELO,
        max_tokens=max_tokens,
        system=[{"type": "text", "text": sistema, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": mensaje}],
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": formato}},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if r.stop_reason in ("refusal", "max_tokens"):
        raise RuntimeError(f"el modelo paró: {r.stop_reason}")
    texto = next((b.text for b in r.content if b.type == "text"), None)
    if not texto:
        raise RuntimeError("respuesta sin texto")
    return json.loads(texto)


def tareas(m: Manual) -> list[tuple[str, str, str, dict[str, Any], Callable[[dict[str, Any]], dict[str, Any]]]]:
    """(juego, id de semilla, mensaje, formato, armar) de cada caso por generar."""
    semillas = {s["semilla_id"]: s for s in map(json.loads, SEMILLAS.read_text(encoding="utf-8").splitlines()) if s}
    salida = []
    for sid in SEMILLAS_QLF:
        s = semillas[sid]
        cat = catalogo(m, [_clave(c["entrada"], i) for c in s["citas"] for i in range(len(m.entradas[c["entrada"]]))]
                       + CATALOGO_QLF)
        claves = [c["clave"] for c in cat]
        salida.append(("que_le_falto", sid, mensaje_que_le_falto(s, cat), formato_que_le_falto(claves),
                       lambda out, s=s: armar_que_le_falto(s, out, m)))
    for sid in SEMILLAS_TERM:
        s = semillas[sid]
        entrada = s["protocolo"]["entrada"]
        cat = catalogo(m, [_clave(entrada, i) for i in range(len(m.entradas[entrada]))] + CATALOGO_TERM)
        claves = [c["clave"] for c in cat]
        habilidades = list(dict.fromkeys([*s["habilidades"], *(["atencion_diferencial"] if entrada.startswith("III-1") else [])]))
        salida.append(("termometro", sid, mensaje_termometro(s, cat, habilidades), formato_termometro(claves, habilidades),
                       lambda out, s=s: armar_termometro(s, out, m)))
    for s in SEMILLAS_FILA:
        salida.append(("la_fila", s["id"], mensaje_la_fila(s), formato_la_fila(),
                       lambda out, s=s: armar_la_fila(s, out, m)))
    return salida


def revisar(cli: Any, juego: str, items: list[dict[str, Any]]) -> dict[str, tuple[bool, list[str]]]:
    vista = [{k: v for k, v in it.items() if k not in ("estado", "ficticio", "semilla_id", "modelo", "dificultad_b")}
             for it in items]
    out = llamar(cli, REVISOR, f"Juego: {juego}\n\nCasos:\n```json\n{json.dumps(vista, ensure_ascii=False, indent=1)}\n```",
                 formato_revision(), max_tokens=8000)
    return {r["id"]: (bool(r["aprobado"]), list(r["problemas"])) for r in out["revisiones"]}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--salida", type=Path, required=True, help="Carpeta para los borradores y el registro.")
    ap.add_argument("--solo", choices=["que_le_falto", "termometro", "la_fila"], help="Generar solo este juego.")
    ap.add_argument("--limite", type=int, default=0, help="Máximo de casos por generar (0 = todos).")
    ap.add_argument("--max-reintentos", type=int, default=30, help="Casos rechazados que se generan otra vez.")
    ap.add_argument("--hilos", type=int, default=6)
    args = ap.parse_args()
    args.salida.mkdir(parents=True, exist_ok=True)
    m = manual()
    pendientes = [t for t in tareas(m) if args.solo in (None, t[0])]
    if args.limite:
        pendientes = pendientes[: args.limite]
    cli = cliente()
    candado = threading.Lock()
    llamadas = {"n": 0}
    registro = args.salida / "registro.jsonl"
    aprobados: dict[str, list[dict[str, Any]]] = {}

    def una(t, previos):
        juego, sid, msg, formato, armar = t
        if previos:
            msg += ("\n\nUna versión anterior de este caso no pasó la revisión por esto:\n"
                    + "\n".join(f"- {x}" for x in previos) + "\nEscribe una versión nueva que lo corrija.")
        try:
            with candado:
                llamadas["n"] += 1
            out = llamar(cli, SISTEMA, msg, formato)
            item = armar(out)
            return t, item, problemas_de_forma(juego, item, m), out.get("notas", "")
        except Exception as e:  # noqa: BLE001 — se registra y se descarta
            return t, None, [f"{type(e).__name__}: {e}"], ""

    def rev(lote):
        juego, items = lote
        with candado:
            llamadas["n"] += 1
        try:
            return juego, items, revisar(cli, juego, items), None
        except Exception as e:  # noqa: BLE001
            return juego, items, {}, f"{type(e).__name__}: {e}"

    ronda = [(t, []) for t in pendientes]
    for numero in (1, 2):
        rechazados: list[tuple[Any, list[str]]] = []
        generados: dict[str, list[tuple[Any, dict[str, Any]]]] = {}
        with ThreadPoolExecutor(args.hilos) as pool, registro.open("a", encoding="utf-8") as reg:
            for t, item, problemas, notas in pool.map(lambda x: una(*x), ronda):
                juego, sid = t[0], t[1]
                reg.write(json.dumps({"ronda": numero, "fase": "generar", "juego": juego, "semilla": sid,
                                      "problemas": problemas, "notas": notas, "item": item}, ensure_ascii=False) + "\n")
                print(f"{'✓' if item and not problemas else '✗'} {juego} {sid} {'; '.join(problemas)[:200]}")
                if item and not problemas:
                    generados.setdefault(juego, []).append((t, item))
                else:
                    rechazados.append((t, problemas))
        lotes = [(j, [it for _, it in pares[i:i + 5]]) for j, pares in generados.items() for i in range(0, len(pares), 5)]
        tarea_de = {it["id"]: t for pares in generados.values() for t, it in pares}
        with ThreadPoolExecutor(args.hilos) as pool, registro.open("a", encoding="utf-8") as reg:
            for juego, items, veredictos, error in pool.map(rev, lotes):
                for it in items:
                    ok, problemas = veredictos.get(it["id"], (False, [error or "sin veredicto"]))
                    reg.write(json.dumps({"ronda": numero, "fase": "revisar", "juego": juego, "id": it["id"],
                                          "aprobado": ok, "problemas": problemas, "item": it}, ensure_ascii=False) + "\n")
                    print(f"{'✓' if ok else '✗'} revisión {it['id']} {'; '.join(problemas)[:200]}")
                    if ok:
                        aprobados.setdefault(juego, []).append(it)
                    else:
                        rechazados.append((tarea_de[it["id"]], problemas))
        ronda = rechazados[: args.max_reintentos]
        if not ronda:
            break

    for juego, items in aprobados.items():
        (args.salida / f"{juego}.json").write_text(
            json.dumps({"juego": juego, "items": sorted(items, key=lambda i: i["id"])}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")
    print(f"Llamadas a {MODELO}: {llamadas['n']}. Aprobados: { {j: len(v) for j, v in aprobados.items()} }")


if __name__ == "__main__":
    main()

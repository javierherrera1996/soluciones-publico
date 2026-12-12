"""Revisa los casos que generó el modelo antes de que una persona los apruebe.

Cada línea del archivo de entrada es un JSON con esta forma:
  {"semilla_id": "...", "juego": "conversacion|que_le_falto|traducelo_claro|termometro",
   "item": {...el caso, en el formato de su juego...},
   "fuentes": [{"entrada": "III-2.7", "pagina_impresa": 60, "texto": "frase exacta del Manual"}],
   "aprobado": false, "notas": "..."}

Uso:
  python -I -X utf8 revisar_casos.py <generados.jsonl> <manual_indice.json> <carpeta formatos/> \
      <contratos/schemas/caso_contenido.schema.json> [--exportar <contenido/casos/>]

Con --exportar, escribe en contenido/casos/ solo las conversaciones con "aprobado": true y sin errores,
y les pone un `orden` que sigue al último que ya existe, de la más fácil a la más difícil.
Usa jsonschema si está instalado; si no, un validador propio con las reglas que usan estos formatos.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

args = sys.argv[1:]
exportar = None
if "--exportar" in args:
    i = args.index("--exportar")
    exportar = Path(args[i + 1])
    args = args[:i] + args[i + 2:]
gen_path, manual_path, formatos_dir, caso_schema_path = args[:4]

SCHEMAS = {
    "conversacion": json.load(open(caso_schema_path, encoding="utf-8")),
    "que_le_falto": json.load(open(Path(formatos_dir) / "que_le_falto.schema.json", encoding="utf-8")),
    "traducelo_claro": json.load(open(Path(formatos_dir) / "traducelo_claro.schema.json", encoding="utf-8")),
    "termometro": json.load(open(Path(formatos_dir) / "termometro.schema.json", encoding="utf-8")),
}

# ------------------------------------------------------------------ validador
try:
    import jsonschema

    def validar(inst, schema):
        v = jsonschema.Draft202012Validator(schema)
        return [f"{'/'.join(map(str, e.path)) or '(raíz)'}: {e.message}" for e in v.iter_errors(inst)]
except ImportError:
    TIPOS = {"object": dict, "array": list, "string": str, "boolean": bool, "integer": int, "number": (int, float)}

    def validar(inst, s, ruta="(raíz)"):
        e = []
        t = s.get("type")
        if t:
            ok = isinstance(inst, TIPOS[t]) and not (t in ("integer", "number") and isinstance(inst, bool))
            if not ok:
                return [f"{ruta}: debe ser {t}"]
        if "enum" in s and inst not in s["enum"]:
            e.append(f"{ruta}: {inst!r} no está en {s['enum']}")
        if "const" in s and inst != s["const"]:
            e.append(f"{ruta}: debe ser {s['const']!r}")
        if isinstance(inst, str):
            if len(inst) < s.get("minLength", 0):
                e.append(f"{ruta}: texto vacío")
            if "pattern" in s and not re.search(s["pattern"], inst):
                e.append(f"{ruta}: {inst!r} no cumple {s['pattern']}")
        if isinstance(inst, (int, float)) and not isinstance(inst, bool):
            if "minimum" in s and inst < s["minimum"]:
                e.append(f"{ruta}: menor que {s['minimum']}")
            if "maximum" in s and inst > s["maximum"]:
                e.append(f"{ruta}: mayor que {s['maximum']}")
        if isinstance(inst, list):
            if len(inst) < s.get("minItems", 0):
                e.append(f"{ruta}: necesita al menos {s['minItems']}")
            if "maxItems" in s and len(inst) > s["maxItems"]:
                e.append(f"{ruta}: máximo {s['maxItems']}")
            if s.get("uniqueItems") and len({json.dumps(x, sort_keys=True) for x in inst}) != len(inst):
                e.append(f"{ruta}: hay repetidos")
            for k, x in enumerate(inst):
                if "items" in s:
                    e += validar(x, s["items"], f"{ruta}/{k}")
            if "contains" in s and not any(not validar(x, s["contains"]) for x in inst):
                e.append(f"{ruta}: ningún elemento cumple 'contains'")
        if isinstance(inst, dict):
            for r in s.get("required", []):
                if r not in inst:
                    e.append(f"{ruta}: falta '{r}'")
            props = s.get("properties", {})
            for k, x in inst.items():
                if k in props:
                    e += validar(x, props[k], f"{ruta}/{k}")
                elif s.get("additionalProperties") is False:
                    e.append(f"{ruta}: sobra '{k}'")
        return e

# ------------------------------------------------------------- citas del Manual
manual = json.load(open(manual_path, encoding="utf-8"))
CITAS = {e["id"]: [c["texto"] for c in e["citas"]] for e in manual["entradas"]}


def norm(s):
    s = unicodedata.normalize("NFKC", s).replace("“", '"').replace("”", '"').replace("«", '"').replace("»", '"')
    return " ".join(s.split()).lower()


def cita_existe(f):
    textos = CITAS.get(f.get("entrada"), [])
    t = norm(f.get("texto", ""))
    return len(t) >= 8 and any(t in norm(x) for x in textos)


# ----------------------------------------------------------------- otras reglas
PRIVADO = [
    (r"[\w.+-]+@[\w-]+\.[\w.]+", "correo"),
    (r"\d[\d .-]{6,}\d", "número largo (teléfono o documento)"),
    (r"(?i)\b(c[ée]dula|c\.c\.)\s*(n[°º.o]*\s*)?\d", "número de cédula"),
    (r"(?i)\b(calle|carrera|cra|kr|cl|avenida|av\.?|diagonal|transversal)\s*\d+\s*(#|n[°º.o])", "dirección"),
]
TUTEO = re.compile(r"(?i)\b(tú|tienes|puedes|quieres|debes|necesitas|vienes|estás)\b")


def palabras(s):
    return len(re.findall(r"\w+", s))


def textos(item):
    if isinstance(item, dict):
        for v in item.values():
            yield from textos(v)
    elif isinstance(item, list):
        for v in item:
            yield from textos(v)
    elif isinstance(item, str):
        yield item


def reglas(juego, it):
    err, av = [], []
    for t in textos(it):
        for pat, nombre in PRIVADO:
            if re.search(pat, t):
                err.append(f"posible dato real ({nombre}): {t[:60]!r}")
    if juego == "conversacion":
        if palabras(it.get("respuesta_modelo", "")) > 70:
            err.append("respuesta_modelo pasa de 70 palabras")
        if len(re.findall(r"[.!?]+(\s|$)", it.get("enunciado", ""))) > 3:
            av.append("enunciado de más de 3 frases")
        if TUTEO.search(it.get("respuesta_modelo", "")):
            av.append("la respuesta modelo parece tutear: debe ser de «usted»")
    elif juego == "que_le_falto":
        for k in ("respuesta_colega", "respuesta_mejorada"):
            if palabras(it.get(k, "")) > 70:
                err.append(f"{k} pasa de 70 palabras")
        ops = it.get("opciones", [])
        if ops and all(o.get("falta") for o in ops):
            err.append("todas las opciones son correctas: tiene que haber distractores")
        if len({o.get("id") for o in ops}) != len(ops):
            err.append("ids de opciones repetidos")
    elif juego == "traducelo_claro":
        if palabras(it.get("frase_funcionario", "")) > 45:
            err.append("frase_funcionario pasa de 45 palabras")
        if palabras(it.get("version_clara", "")) >= palabras(it.get("frase_funcionario", "")) + 10:
            av.append("la versión clara es bastante más larga que la original")
        if TUTEO.search(it.get("version_clara", "")):
            av.append("la versión clara parece tutear")
    elif juego == "termometro":
        nodos = {n.get("id"): n for n in it.get("nodos", [])}
        if it.get("inicio") not in nodos:
            err.append("'inicio' no es ningún nodo")
        for n in nodos.values():
            if palabras(n.get("ciudadano", "")) > 40:
                av.append(f"nodo {n['id']}: el ciudadano habla más de 40 palabras")
            if n.get("fin") and n.get("opciones"):
                err.append(f"nodo {n['id']}: es final y tiene opciones")
            if not n.get("fin") and not 2 <= len(n.get("opciones", [])) <= 3:
                err.append(f"nodo {n['id']}: necesita 2 o 3 opciones")
            for o in n.get("opciones", []):
                if o.get("va_a") not in nodos:
                    err.append(f"nodo {n['id']}: va_a {o.get('va_a')!r} no existe")
                if o.get("cita", {}).get("entrada") not in CITAS:
                    err.append(f"nodo {n['id']}: la cita {o.get('cita')} no es una entrada del Manual")
        # todos los nodos se alcanzan desde el inicio
        vistos, pila = set(), [it.get("inicio")]
        while pila:
            x = pila.pop()
            if x in nodos and x not in vistos:
                vistos.add(x)
                pila += [o.get("va_a") for o in nodos[x].get("opciones", [])]
        if set(nodos) - vistos:
            av.append(f"nodos que no se alcanzan: {sorted(set(nodos) - vistos)}")
        if not any(n.get("fin") for n in nodos.values()):
            err.append("no hay ningún nodo final")
    return err, av


# --------------------------------------------------------------------- revisar
lineas = [l for l in open(gen_path, encoding="utf-8") if l.strip()]
ids, firmas, buenos, resumen = set(), set(), [], {"ok": 0, "con_errores": 0, "avisos": 0}
for n, l in enumerate(lineas, 1):
    err, av = [], []
    try:
        g = json.loads(l)
    except json.JSONDecodeError as e:
        print(f"línea {n}: no es JSON ({e})")
        resumen["con_errores"] += 1
        continue
    juego, it = g.get("juego"), g.get("item")
    if juego not in SCHEMAS or not isinstance(it, dict):
        err.append("falta 'juego' válido o 'item'")
    else:
        err += validar(it, SCHEMAS[juego])
        e2, a2 = reglas(juego, it)
        err += e2
        av += a2
        if it.get("id") in ids:
            err.append(f"id repetido: {it.get('id')}")
        ids.add(it.get("id"))
        firma = norm(it.get("enunciado") or it.get("frase_funcionario") or json.dumps(it.get("nodos", ""))[:200])
        if firma in firmas:
            av.append("se parece a otro caso (mismo texto de entrada)")
        firmas.add(firma)
    fuentes = g.get("fuentes") or []
    if not fuentes:
        err.append("sin fuentes: cada caso cita al menos una frase del Manual")
    for f in fuentes:
        if not cita_existe(f):
            err.append(f"la cita no está tal cual en {f.get('entrada')}: {f.get('texto', '')[:60]!r}")
    estado = "ERRORES" if err else ("AVISOS" if av else "OK")
    resumen["con_errores" if err else "ok"] += 1
    resumen["avisos"] += bool(av)
    print(f"línea {n} · {g.get('semilla_id')} · {juego} · {it.get('id') if isinstance(it, dict) else '?'}: {estado}")
    for x in err:
        print(f"   ✗ {x}")
    for x in av:
        print(f"   ! {x}")
    if not err:
        buenos.append(g)

print(f"\n{len(lineas)} casos: {resumen['ok']} sin errores ({resumen['avisos']} con avisos), {resumen['con_errores']} con errores.")

if exportar:
    exportar.mkdir(parents=True, exist_ok=True)
    existentes = [json.load(open(p, encoding="utf-8")) for p in exportar.glob("caso-*.json")]
    orden = max([c.get("orden", 0) for c in existentes] or [0])
    nuevos = sorted([g["item"] for g in buenos if g["juego"] == "conversacion" and g.get("aprobado") is True],
                    key=lambda c: c["dificultad_b"])
    for c in nuevos:
        destino = exportar / f"{c['id']}.json"
        if destino.exists():
            print(f"ya existe, no lo piso: {destino.name}")
            continue
        orden += 1
        c["orden"] = orden
        destino.write_text(json.dumps(c, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"exportado: {destino.name} (orden {orden})")
    print(f"{len(nuevos)} conversaciones aprobadas. Corran el validador del repositorio antes del PR.")

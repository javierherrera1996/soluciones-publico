"""Convierte las semillas en casos de juego con un modelo de Claude.

Lee semillas_casos.jsonl (una semilla por línea), le pide al modelo un caso por semilla
con salida estructurada y escribe generados.jsonl. No aprueba nada: después hay que correr
revisar_casos.py y una persona marca "aprobado": true en los que sirven.

Uso, desde la raíz del repositorio:
  uv run --with anthropic python -I docs/contexto/juegos/generar_casos.py \
      docs/contexto/juegos/semillas_casos.jsonl generados.jsonl --juego conversacion --limite 10

  --solo-prompts   no llama al modelo; escribe lo que se le mandaría (para revisar o pegarlo en un chat)
  --modelo         por defecto MODEL_PRECISO del .env; si no existe, claude-opus-5-5
  --hilos          llamadas en paralelo (4 por defecto)

Si se corta, se vuelve a correr igual: salta las semillas que ya están en la salida.
Credenciales: `ant auth login` o la variable ANTHROPIC_API_KEY. Nunca se escriben en el repositorio.
"""
import argparse
import copy
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("semillas")
ap.add_argument("salida")
ap.add_argument("--repo", default=".", help="raíz del repositorio, para contratos/ y contenido/")
ap.add_argument("--formatos", default=str(AQUI / "formatos"))
ap.add_argument("--juego", choices=["conversacion", "que_le_falto", "traducelo_claro", "termometro"])
ap.add_argument("--limite", type=int)
ap.add_argument("--hilos", type=int, default=4)
ap.add_argument("--modelo", default=os.environ.get("MODEL_PRECISO") or "claude-opus-5-5")
ap.add_argument("--esfuerzo", default="medium", choices=["low", "medium", "high"])
ap.add_argument("--solo-prompts", action="store_true")
args = ap.parse_args()

repo = Path(args.repo)
FORMATO = {
    "conversacion": json.load(open(repo / "contratos/schemas/caso_contenido.schema.json", encoding="utf-8")),
    "que_le_falto": json.load(open(Path(args.formatos) / "que_le_falto.schema.json", encoding="utf-8")),
    "traducelo_claro": json.load(open(Path(args.formatos) / "traducelo_claro.schema.json", encoding="utf-8")),
    "termometro": json.load(open(Path(args.formatos) / "termometro.schema.json", encoding="utf-8")),
}
RUBRICA = json.load(open(repo / "contenido/rubrica.json", encoding="utf-8"))
PREFIJO = {"conversacion": "caso-", "que_le_falto": "", "traducelo_claro": "", "termometro": ""}  # s-qlf-004 -> qlf-004

# La salida estructurada acepta solo una parte de JSON Schema. Se quitan las reglas de largo,
# rango y patrón; revisar_casos.py las vuelve a revisar todas después, con el formato completo.
QUITAR = {"$schema", "$id", "title", "minLength", "maxLength", "minimum", "maximum", "pattern",
          "contains", "maxItems", "uniqueItems", "exclusiveMinimum", "exclusiveMaximum", "format"}


def simplificar(s):
    if isinstance(s, dict):
        out = {k: simplificar(v) for k, v in s.items() if k not in QUITAR}
        if out.get("minItems", 0) > 1:
            out.pop("minItems")
        if out.get("type") == "object":
            out["additionalProperties"] = False
        return out
    if isinstance(s, list):
        return [simplificar(x) for x in s]
    return s


def esquema_salida(juego):
    item = copy.deepcopy(FORMATO[juego])
    for campo in ("id", "orden"):  # los pone este script, no el modelo
        item.get("properties", {}).pop(campo, None)
        if campo in item.get("required", []):
            item["required"].remove(campo)
    return simplificar({
        "type": "object",
        "properties": {
            "item": item,
            "fuentes": {"type": "array", "minItems": 1, "items": {
                "type": "object",
                "properties": {"entrada": {"type": "string"}, "pagina_impresa": {"type": "integer"},
                               "texto": {"type": "string"}},
                "required": ["entrada", "pagina_impresa", "texto"]}},
            "notas": {"type": "string"},
        },
        "required": ["item", "fuentes", "notas"],
    })


SISTEMA = f"""Eres guionista de casos de práctica para Cuidadores Play, una app donde las servidoras y los
servidores de atención a la ciudadanía de Bogotá practican con casos cortos. Recibes UNA semilla en JSON
y devuelves UN caso para el juego que dice la semilla, en el formato pedido.

Reglas que no se rompen:
1. Todo es ficticio. Nada de nombres completos de personas, cédulas, teléfonos, correos, direcciones ni
   números de radicado. Si hace falta un nombre, solo un nombre de pila común.
2. No presentes como oficial un trámite, requisito, costo o plazo de una entidad real. Usa trámites
   genéricos («el certificado», «el formulario», «la ventanilla 4») y compromisos concretos pero
   ficticios («le llega la respuesta a su correo antes del viernes»).
3. Lo que diga el servidor sigue las citas del Manual que trae la semilla y no contradice ninguna.
   El caso del Manual que trae la semilla es solo para entender la situación: tu caso tiene que ser otro.
4. En "fuentes" pon de 1 a 4 citas que tu caso aplica, tomadas SOLO de la semilla, con "entrada",
   "pagina_impresa" y "texto" copiado exacto, sin cambiar ni una coma.
5. El ciudadano habla en primera persona, como se habla en Bogotá, sin groserías fuertes. El servidor
   trata siempre de «usted».
6. El tema de la semilla sale de peticiones reales: úsalo para que el caso suene real, sin inventar
   hechos de una petición real.
7. Respeta a cada población: sin estereotipos ni burlas; usa los términos que el Manual recomienda y
   nunca los que pide evitar.
8. Si la semilla no encaja bien (el tema no pega con el protocolo), entrega el mejor caso posible y
   cuenta en "notas" qué ajustaste. Si todo encaja, "notas" puede ir vacío.

Rúbrica con la que se califica (contenido/rubrica.json):
{json.dumps(RUBRICA, ensure_ascii=False, indent=1)}

Según el juego:
- conversacion: el formato es el de contratos/schemas/caso_contenido.schema.json. "enunciado" es lo
  primero que dice el ciudadano, 1 a 3 frases. "respuesta_modelo" tiene máximo 70 palabras y saca 1 en
  los cuatro criterios de la rúbrica. Copia de la semilla canal, habilidades, perfil y dificultad_b.
  "titulo" corto, sin el nombre de la población si no hace falta.
- que_le_falto: "respuesta_colega" (máximo 70 palabras) cumple bien todo menos el criterio de
  "criterio_que_falta", que falta del todo. Da 4 a 6 "opciones": las que faltan llevan "falta": true
  (al menos la del criterio pedido) y las demás son cosas que la respuesta SÍ tiene ("falta": false).
  "explicacion" dice por qué falta, con la regla del Manual. "respuesta_mejorada" es la misma respuesta
  con lo que faltaba, máximo 70 palabras.
- traducelo_claro: "frase_funcionario" (máximo 45 palabras) suena a funcionario y rompe la regla de la
  semilla (jerga, siglas, voz pasiva o frase larga). "datos_obligatorios" son 2 a 4 datos que la versión
  clara no puede perder. "version_clara" usa frases cortas y «usted», no pierde ningún dato y no es mucho
  más larga que la original. Copia "tiempo_s" de la semilla.
- termometro: el ánimo va de 0 (furioso) a 100 (tranquilo). "animo_inicial" según el ánimo de la
  semilla: muy alterado 10 a 20, angustiado 20 a 30, molesto 25 a 35, preocupado 35 a 45. "meta": 70.
  Usa exactamente 7 nodos: t1, t2-mejor, t2-peor, t3-mejor, t3-peor, fin-bien y fin-mal; "inicio": "t1".
  Cada nodo que no es final tiene 3 opciones: una que sigue el Manual (efecto +15 a +30, va al nodo
  -mejor del turno siguiente), una que usa algo que el Manual pide evitar (efecto -15 a -30, va al -peor)
  y una tibia (efecto -5 a +5, va al -peor). Desde t3, la buena va a fin-bien y las otras a fin-mal.
  Los nodos fin tienen "fin": true y "opciones": []. Cada opción trae "retro" (una frase) y "cita" con la
  entrada y la página de la semilla que la respalda.
"""


def mensaje(semilla):
    s = {k: v for k, v in semilla.items() if k != "formato"}
    return (f"Semilla:\n```json\n{json.dumps(s, ensure_ascii=False, indent=1)}\n```\n"
            f"Devuelve el caso para el juego «{semilla['juego']}».")


semillas = [json.loads(l) for l in open(args.semillas, encoding="utf-8") if l.strip()]
if args.juego:
    semillas = [s for s in semillas if s["juego"] == args.juego]
hechas = set()
if Path(args.salida).exists():
    hechas = {json.loads(l)["semilla_id"] for l in open(args.salida, encoding="utf-8") if l.strip()}
pendientes = [s for s in semillas if s["semilla_id"] not in hechas][: args.limite]

if args.solo_prompts:
    with open(args.salida, "w", encoding="utf-8") as f:
        f.write("=== SISTEMA ===\n" + SISTEMA + "\n")
        for s in pendientes:
            f.write(f"\n=== {s['semilla_id']} · formato de salida ===\n"
                    + json.dumps(esquema_salida(s["juego"]), ensure_ascii=False) + "\n")
            f.write(f"=== {s['semilla_id']} · mensaje ===\n" + mensaje(s) + "\n")
    print(f"{len(pendientes)} prompts escritos en {args.salida}. No se llamó al modelo.")
    raise SystemExit

import anthropic  # noqa: E402  (solo hace falta si de verdad se llama al modelo)

client = anthropic.Anthropic()
# Respaldo del servidor si el modelo declina por seguridad (solo en estos modelos).
CON_RESPALDO = {"claude-opus-5-5", "claude-sonnet-5-5", "claude-opus-5", "claude-fable-5-1", "claude-fable-5-2"}
extra = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"} if args.modelo in CON_RESPALDO else {}
candado = threading.Lock()
uso = {"entrada": 0, "salida": 0, "cache": 0, "ok": 0, "fallas": 0}
numero = {"n": len(hechas)}


def generar(semilla):
    r = client.beta.messages.create(
        model=args.modelo,
        max_tokens=8000,
        system=[{"type": "text", "text": SISTEMA, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": mensaje(semilla)}],
        output_config={"effort": args.esfuerzo,
                       "format": {"type": "json_schema", "schema": esquema_salida(semilla["juego"])}},
        **extra,
    )
    if r.stop_reason in ("refusal", "max_tokens"):
        return r, None, f"el modelo paró: {r.stop_reason}"
    texto = next((b.text for b in r.content if b.type == "text"), None)
    if not texto:
        return r, None, "respuesta sin texto"
    return r, json.loads(texto), None


with open(args.salida, "a", encoding="utf-8") as f, ThreadPoolExecutor(args.hilos) as pool:
    futuros = {pool.submit(generar, s): s for s in pendientes}
    for fut in as_completed(futuros):
        s = futuros[fut]
        try:
            r, out, problema = fut.result()
        except (anthropic.APIError, json.JSONDecodeError) as e:
            r, out, problema = None, None, f"{type(e).__name__}: {e}"
        with candado:
            if r is not None:
                uso["entrada"] += r.usage.input_tokens
                uso["salida"] += r.usage.output_tokens
                uso["cache"] += getattr(r.usage, "cache_read_input_tokens", 0) or 0
            if out is None:
                uso["fallas"] += 1
                print(f"✗ {s['semilla_id']}: {problema}")
                continue
            numero["n"] += 1
            item = out["item"]
            item["id"] = PREFIJO[s["juego"]] + s["semilla_id"][2:]  # caso-conv-027, qlf-004, tc-028, term-001
            if s["juego"] == "conversacion":
                item["orden"] = 1000 + numero["n"]  # provisional; revisar_casos.py --exportar lo renumera
            f.write(json.dumps({"semilla_id": s["semilla_id"], "juego": s["juego"], "ficticio": True,
                                "aprobado": False, "refuerza_cursos": s.get("refuerza_cursos", []),
                                "modelo": r.model, "item": item, "fuentes": out["fuentes"],
                                "notas": out.get("notas", "")}, ensure_ascii=False) + "\n")
            f.flush()
            uso["ok"] += 1
            print(f"✓ {s['semilla_id']} → {item['id']}")

print(f"\n{uso['ok']} casos nuevos, {uso['fallas']} fallas. Tokens: {uso['entrada']} de entrada "
      f"({uso['cache']} leídos de caché) y {uso['salida']} de salida. Modelo: {args.modelo}.")
print("Siguiente paso: revisar_casos.py sobre", args.salida)

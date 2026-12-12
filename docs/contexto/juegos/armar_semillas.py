"""Arma las semillas para generar casos de los juegos de Cuidadores Play.

Una semilla es el encargo de UN caso: juego, canal, perfil del ciudadano, tema real
y las frases exactas del Manual que el caso tiene que respetar. Otro proceso (un
modelo de lenguaje, con el prompt de GENERAR_CASOS.md) convierte cada semilla en
un caso, y una persona lo revisa antes de que entre a contenido/.

Uso:
  python -I -X utf8 armar_semillas.py <manual_indice.json> <motivos_incumplimiento.csv> \
      <temas_peticiones_gobierno.csv> <salida.jsonl> [cursos_ejemplo.json]

Si se le pasa cursos_ejemplo.json, cada semilla dice qué curso refuerza: el que usa la
misma entrada del Manual. Esa entrada es la llave que une cursos y juegos.

No inventa nada: copia las frases del Manual tal cual, con capítulo y página.
"""
import csv
import itertools
import json
import re
import sys
from collections import Counter, defaultdict

manual_path, motivos_path, temas_path, salida = sys.argv[1:5]
cursos_path = sys.argv[5] if len(sys.argv) > 5 else None
manual = json.load(open(manual_path, encoding="utf-8"))
E = {e["id"]: e for e in manual["entradas"]}

# ---------------------------------------------------------------- temas reales
SIGLAS = {"sitp": "SITP", "ley": "Ley", "bogotá": "Bogotá"}


def legible(s):
    s = s.strip().lower()
    s = s[0].upper() + s[1:]
    return " ".join(SIGLAS.get(p, p) for p in s.split(" "))


temas = []
for r in csv.DictReader(open(temas_path, encoding="utf-8-sig")):
    sub = r["subtema"]
    if re.match(r"^\d+:", sub) or "OTRO" in sub or sub.startswith("TRASLADO A"):
        continue  # nombres de dependencias, "¿Otro?" o acciones: no son temas
    temas.append({"tema": legible(sub), "peticiones": int(r["peticiones"]),
                  "fuente": f"Peticiones a la Secretaría de Gobierno, {r['desde']} a {r['hasta']} (datos abiertos)",
                  "url": r["url"]})
tema_ciclo = itertools.cycle(temas)

# ------------------------------------------------------- motivos de incumplimiento
motivos = defaultdict(Counter)
periodos = set()
for r in csv.DictReader(open(motivos_path, encoding="utf-8-sig")):
    periodos.add(r["periodo"])
    if r["motivo"].strip() != "No cumple":
        motivos[r["criterio"]][r["motivo"].strip()] += int(r["respuestas"])
PERIODO = f"{min(periodos)} a {max(periodos)}"


def motivo(criterio, i=0):
    lista = motivos[criterio].most_common()
    if not lista:
        return None
    m, n = lista[i % len(lista)]
    return {"criterio_indice_calidad": criterio, "motivo": m, "respuestas": n, "periodo": PERIODO,
            "fuente": "Reportes de gestión de peticiones de la Secretaría General"}


# ------------------------------------------------------------ citas del Manual
PRIORIDAD = {"frase_recomendada": 0, "frase_a_evitar": 1, "que_hacer": 2, "paso_ciclo": 3, "norma": 4, "definicion": 5}


def cita(eid, c):
    return {"entrada": eid, "clase": c["clase"], "texto": c["texto"], "capitulo": c["capitulo"],
            "pagina_impresa": c["impresa"]}


def citas(eid, n=4, clases=None):
    cs = [c for c in E[eid]["citas"] if clases is None or c["clase"] in clases]
    cs = sorted(cs, key=lambda c: PRIORIDAD.get(c["clase"], 9))
    return [cita(eid, c) for c in cs[:n]]


def protocolo(eid):
    e = E[eid]
    out = {"entrada": eid, "titulo": e["titulo"], "capitulo": e["capitulo"], "resumen": e.get("resumen")}
    if e.get("caso_practico"):
        out["caso_del_manual"] = e["caso_practico"].get("resumen") if isinstance(e["caso_practico"], dict) else e["caso_practico"]
    return out


CANAL_MANUAL = {"ventanilla": "II-presencial-trato", "telefono": "II-telefonico-pautas", "digital": "II-virtual-pautas"}

# -------------------------------------------------------------- perfiles y dificultad
ANIMO_BASE = {"tranquilo": -1.0, "confundido": -0.5, "preocupado": 0.0, "molesto": 0.5, "angustiado": 1.0, "muy alterado": 1.5}


def dificultad(animo, prisa, conocimiento):
    d = ANIMO_BASE[animo] + {"baja": 0, "media": 0.2, "alta": 0.4}[prisa] + {"bajo": 0.2, "medio": 0, "alto": -0.1}[conocimiento]
    return round(max(-3, min(3, d)), 1)


PERFILES = {
    "facil": ("confundido", "baja", "bajo"),
    "dificil": ("molesto", "alta", "medio"),
}
ANIMO_FIJO = {"III-2.5": "angustiado", "III-2.7": "muy alterado", "III-2.7-contencion": "muy alterado",
              "III-2.7-riesgo": "muy alterado", "III-2.10": "molesto", "III-2.4": "molesto"}

# ------------------------------------------------- qué protocolos van a qué canal
# Excluidos de los juegos por sensibles o porque no son una conversación:
EXCLUIDOS = {
    "III-2.1": "violencia contra la mujer: tema sensible; solo con revisión de una profesional",
    "III-2.1-nnaj": "violencia contra niñas, niños y adolescentes: tema sensible",
    "III-2.3": "emergencia interna: es un procedimiento, no una conversación",
    "III-2.6": "sobrecarga del propio servidor: va en los cursos, no como ciudadano simulado",
    "III-2.6-pautas": "sobrecarga del propio servidor: va en los cursos",
    "III-2.8": "fallecimiento en el punto de atención: tema sensible",
    "III-2.9": "enfermedad súbita: es una emergencia de salud",
    "III-1.10-terminologia": "tabla de términos: se usa en Tradúcelo claro",
}
SOLO = {
    "III-1.1": ["ventanilla"], "III-1.3": ["ventanilla"], "III-1.7": ["ventanilla"],
    "III-1.10-fisica": ["ventanilla"], "III-1.10-sordoceguera": ["ventanilla"],
    "III-1.10-visual": ["ventanilla", "telefono"], "III-1.10-auditiva": ["ventanilla", "digital"],
    "III-1.4": ["ventanilla", "telefono"], "III-1.5": ["ventanilla", "telefono"], "III-1.6": ["ventanilla"],
    "III-1.2": ["ventanilla", "telefono"], "III-2.4": ["ventanilla"], "III-2.10": ["ventanilla", "telefono"],
}
HABILIDADES = {
    "poblacion": ["empatia", "lenguaje_claro"],
    "III-2.2": ["gestion_peticiones", "lenguaje_claro"],
    "III-2.4": ["manejo_conflicto", "empatia"],
    "III-2.5": ["empatia", "manejo_conflicto"],
    "III-2.7": ["manejo_conflicto", "empatia"], "III-2.7-contencion": ["manejo_conflicto", "empatia"],
    "III-2.7-riesgo": ["manejo_conflicto"], "III-2.10": ["manejo_conflicto"],
}

semillas = []


# Tipo de habilidad de las hojas oficiales del reto. Las estratégicas aún no tienen juego (D24).
TIPO_HABILIDAD = {"empatia": "socioemocional", "manejo_conflicto": "socioemocional",
                  "lenguaje_claro": "tecnica", "gestion_peticiones": "tecnica"}

# Entrada del Manual -> cursos que la enseñan
CURSOS_POR_ENTRADA = defaultdict(list)
if cursos_path:
    for c in json.load(open(cursos_path, encoding="utf-8"))["cursos"]:
        entradas = {f["entrada"] for l in c["lecciones"] for t in l["tarjetas"] for f in t.get("fuentes", []) if f.get("entrada")}
        for e_id in sorted(entradas):
            CURSOS_POR_ENTRADA[e_id].append(c["id"])


def nueva(juego, **k):
    n = sum(1 for s in semillas if s["juego"] == juego) + 1
    pref = {"conversacion": "conv", "que_le_falto": "qlf", "traducelo_claro": "tc", "termometro": "term"}[juego]
    entradas = {k["protocolo"]["entrada"]} if k.get("protocolo") else set()
    entradas |= {k["regla"]["entrada"]} if k.get("regla") else set()
    entradas |= {c["entrada"] for c in k.get("citas", [])}
    hab = k.get("habilidades") or (["empatia"] if k.get("criterio_que_falta") == "empatia" else ["lenguaje_claro"] if k.get("criterio_que_falta") == "claridad" else ["gestion_peticiones"])
    k.setdefault("habilidades", hab)
    semillas.append({"semilla_id": f"s-{pref}-{n:03d}", "juego": juego,
                     "tipo_habilidad": sorted({TIPO_HABILIDAD[h] for h in k["habilidades"]}),
                     "refuerza_cursos": sorted({c for e_id in entradas for c in CURSOS_POR_ENTRADA.get(e_id, [])}), **k})


# 1) Conversación con el ciudadano simulado ----------------------------------
FORMATO_CASO = "contratos/schemas/caso_contenido.schema.json"
for eid, e in E.items():
    if e["tipo"] not in ("poblacion", "situacion") or eid in EXCLUIDOS:
        continue
    for canal in SOLO.get(eid, ["ventanilla", "telefono", "digital"]):
        for nivel, (animo, prisa, conoc) in PERFILES.items():
            animo = ANIMO_FIJO.get(eid, animo)
            hab = HABILIDADES.get(eid) or (HABILIDADES["poblacion"] if e["tipo"] == "poblacion" else ["empatia", "manejo_conflicto"])
            t = next(tema_ciclo)
            nueva("conversacion", formato=FORMATO_CASO, canal=canal, habilidades=hab,
                  perfil={"animo": animo, "prisa": prisa, "conocimiento_tramite": conoc}, nivel=nivel,
                  dificultad_b=dificultad(animo, prisa, conoc), tema=t, protocolo=protocolo(eid),
                  citas=citas(eid, 4) + citas(CANAL_MANUAL[canal], 1, {"que_hacer", "frase_a_evitar"}),
                  encargo=(f"Una persona de esta población o situación llega por el canal {canal} con este tema. "
                           "Escribe lo que dice al empezar y la respuesta modelo del servidor, cumpliendo las citas."))

# Conversaciones de gestión de peticiones: motivos reales de incumplimiento
for i, (crit, eid) in enumerate(itertools.product(["coherencia", "claridad", "oportunidad", "manejo_sistema"],
                                                  ["II-no-resuelto-inmediato", "II-no-competencia", "II-radicado"])):
    for canal in ["digital", "ventanilla"]:
        t = next(tema_ciclo)
        nivel, (animo, prisa, conoc) = ("dificil", PERFILES["dificil"]) if i % 2 else ("facil", ("preocupado", "media", "medio"))
        nueva("conversacion", formato=FORMATO_CASO, canal=canal, habilidades=["gestion_peticiones", "lenguaje_claro"],
              perfil={"animo": animo, "prisa": prisa, "conocimiento_tramite": conoc}, nivel=nivel,
              dificultad_b=dificultad(animo, prisa, conoc), tema=t, protocolo=protocolo(eid),
              motivo_real=motivo(crit, i), citas=citas(eid, 4),
              encargo=("La persona pregunta por una petición de este tema. El caso debe poner a prueba justo el error real "
                       "del motivo, y la respuesta modelo debe evitarlo."))

# 2) ¿Qué le faltó? -----------------------------------------------------------
# Criterio de la rúbrica del repositorio -> criterio del índice de calidad de la Alcaldía
RUBRICA_A_INDICE = {"empatia": "calidez", "claridad": "claridad", "solucion": "coherencia", "plazo": "oportunidad"}
ENTRADA_POR_CRITERIO = {"empatia": "II-presencial-trato", "claridad": "I-lenguaje-claro-redaccion",
                        "solucion": "II-no-competencia", "plazo": "II-no-resuelto-inmediato"}
for i in range(15):
    for crit, crit_indice in RUBRICA_A_INDICE.items():
        canal = ["ventanilla", "telefono", "digital"][(i + len(crit)) % 3]
        t = next(tema_ciclo)
        nueva("que_le_falto", formato="docs/contexto/juegos/formatos/que_le_falto.schema.json", canal=canal,
              criterio_que_falta=crit, rubrica="contenido/rubrica.json", tema=t,
              motivo_real=motivo(crit_indice, i), citas=citas(ENTRADA_POR_CRITERIO[crit], 3),
              dificultad_b=round(-1.0 + 0.1 * (i % 10), 1),
              encargo=(f"Escribe la respuesta de un colega ficticio que cumple todo menos '{crit}' según la rúbrica. "
                       "Da 4 a 6 opciones tocables; solo las que faltan son correctas."))

# 3) Tradúcelo claro ----------------------------------------------------------
reglas = []
for eid in ["I-lenguaje-claro", "I-lenguaje-claro-indicaciones", "I-lenguaje-claro-redaccion", "I-lenguaje-incluyente",
            "III-1.10-terminologia"]:
    reglas += [cita(eid, c) for c in E[eid]["citas"] if c["clase"] != "definicion"] or [cita(eid, c) for c in E[eid]["citas"]]
for i, regla in enumerate(reglas):
    for j in range(3):
        t = next(tema_ciclo)
        nueva("traducelo_claro", formato="docs/contexto/juegos/formatos/traducelo_claro.schema.json",
              habilidades=["lenguaje_claro"], tema=t, regla=regla, motivo_real=motivo("claridad", i + j),
              tiempo_s=40, dificultad_b=round(-0.5 + 0.5 * j, 1),
              encargo=("Escribe una frase de funcionario sobre este tema que rompa la regla citada (jerga, siglas, "
                       "frases largas o voz pasiva) y su versión clara, sin perder ningún dato."))

# 4) Termómetro del ciudadano ---------------------------------------------------
TERMO = ["III-2.7", "III-2.7-contencion", "III-2.7-riesgo", "III-2.5", "III-2.4", "III-2.10", "III-2.2",
         "III-1.3", "III-1.8", "III-1.9", "III-1.12", "III-1.10-psicosocial", "III-1.14", "III-1.11"]
for eid in TERMO:
    for canal in SOLO.get(eid, ["ventanilla", "telefono", "digital"])[:2]:
        for animo in (["muy alterado"] if eid.startswith("III-2.7") else ["molesto", "angustiado"] if eid == "III-2.5" else ["molesto", "preocupado"]):
            t = next(tema_ciclo)
            nueva("termometro", formato="docs/contexto/juegos/formatos/termometro.schema.json",
                  canal=canal, habilidades=["empatia", "manejo_conflicto"], perfil={"animo": animo, "prisa": "media", "conocimiento_tramite": "medio"}, tema=t,
                  protocolo=protocolo(eid), citas=citas(eid, 6, {"frase_recomendada", "frase_a_evitar", "que_hacer"}),
                  dificultad_b=dificultad(animo, "media", "medio"),
                  encargo=("Arma un árbol de 3 turnos. En cada turno, 3 opciones: una que sigue el Manual (sube el ánimo), "
                           "una que usa una frase a evitar (lo baja) y una tibia. Cada opción cita la frase que la respalda."))

with open(salida, "w", encoding="utf-8") as f:
    for s in semillas:
        f.write(json.dumps(s, ensure_ascii=False) + "\n")
print(Counter(s["juego"] for s in semillas), "total", len(semillas))
print("con curso que refuerzan:", sum(1 for s in semillas if s["refuerza_cursos"]), Counter(c for s in semillas for c in s["refuerza_cursos"]))
print("excluidos:", ", ".join(EXCLUIDOS))

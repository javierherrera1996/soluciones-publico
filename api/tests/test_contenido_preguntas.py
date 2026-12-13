"""Banco de preguntas cerradas en contenido/preguntas/ (manual.json, con_imagen.json y estrategicas.json).

Cada cita del Manual se comprueba con la misma regla que usa la API (`cita_en_texto`), contra la cita del
índice o contra el texto de su página; cada imagen trae su texto alternativo; cada pregunta entrena una de las
diez habilidades y su grupo es la dimensión de esa habilidad (SPEC §4, «Dos ejes»); y los conteos cumplen lo pedido.
"""

import json
import pathlib
import re
import unicodedata
from collections import Counter

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from app.db.modelos import DIMENSION_DE_HABILIDAD
from app.preguntas.citas import cita_en_texto

RAIZ = pathlib.Path(__file__).resolve().parents[2]
CARPETA = RAIZ / "contenido" / "preguntas"
DATOS = RAIZ / "docs" / "contexto" / "datos"
HABILIDADES = tuple(DIMENSION_DE_HABILIDAD)  # las diez
ESTRATEGICAS = ("orientacion_ciudadania", "trabajo_equipo", "adaptacion_aprendizaje")
VF = ["Verdadero", "Falso"]


def leer(nombre: str) -> list[dict]:
    return json.loads((CARPETA / nombre).read_text(encoding="utf-8"))["preguntas"]


MANUAL = leer("manual.json")
CON_IMAGEN = leer("con_imagen.json")
ESTRATEGICAS_NUEVAS = leer("estrategicas.json")
TODAS = MANUAL + CON_IMAGEN + ESTRATEGICAS_NUEVAS

INDICE = {e["id"]: e for e in json.loads((DATOS / "manual_indice.json").read_text(encoding="utf-8"))["entradas"]}
_TEXTO = (DATOS / "manual_por_pagina.txt").read_text(encoding="utf-8")
_CORTES = list(re.finditer(r"^===== PDF p\. (\d+) \|.*=====$", _TEXTO, re.M))
PAGINAS = {
    int(m.group(1)): _TEXTO[m.end() : _CORTES[i + 1].start() if i + 1 < len(_CORTES) else len(_TEXTO)]
    for i, m in enumerate(_CORTES)
}

_SCHEMAS = {
    r.name.removesuffix(".schema.json"): json.loads(r.read_text(encoding="utf-8"))
    for r in (RAIZ / "contratos" / "schemas").glob("*.schema.json")
}
_REGISTRO = Registry().with_resources((s["$id"], Resource.from_contents(s)) for s in _SCHEMAS.values())
NUEVA = Draft202012Validator(_SCHEMAS["nueva_pregunta"], registry=_REGISTRO, format_checker=Draft202012Validator.FORMAT_CHECKER)

FUENTES_MANUAL = [
    pytest.param(p, f, id=f"{p['id']}-{n}")
    for p in TODAS
    for n, f in enumerate(p["fuentes"])
    if f["tipo"] == "manual"
]


def test_hay_preguntas_en_los_tres_archivos():
    assert MANUAL and CON_IMAGEN and ESTRATEGICAS_NUEVAS
    assert len(FUENTES_MANUAL) >= len(TODAS)
    assert {r.name for r in CARPETA.glob("*.json")} == {"manual.json", "con_imagen.json", "estrategicas.json"}


@pytest.mark.parametrize("pregunta", TODAS, ids=lambda p: p["id"])
def test_cada_pregunta_cumple_nueva_pregunta_y_las_reglas_del_banco(pregunta):
    sin_id = {k: v for k, v in pregunta.items() if k != "id"}
    assert not [e.message for e in NUEVA.iter_errors(sin_id)]
    assert pregunta["estado"] == "aprobada"
    assert pregunta["curso"] is None
    assert -1.5 <= pregunta["dificultad_b"] <= 1.5
    assert pregunta["explicacion"].strip()
    assert any(f["tipo"] == "manual" for f in pregunta["fuentes"])
    if pregunta["tipo"] == "verdadero_falso":
        assert pregunta["opciones"] == VF
    else:
        assert len(pregunta["opciones"]) == 4
        assert len(set(pregunta["opciones"])) == 4
        assert not any("todas las anteriores" in o.lower() or "ninguna de las anteriores" in o.lower() for o in pregunta["opciones"])
    assert pregunta["habilidad"] in HABILIDADES
    assert pregunta["grupo"] == DIMENSION_DE_HABILIDAD[pregunta["habilidad"]]


def test_ids_unicos_y_con_su_prefijo():
    ids = [p["id"] for p in TODAS]
    assert len(ids) == len(set(ids))
    assert all(re.fullmatch(r"m-[a-z]+-\d{2}", p["id"]) for p in MANUAL + ESTRATEGICAS_NUEVAS)
    assert all(re.fullmatch(r"i-[a-z]+(-[a-z]+)*", p["id"]) for p in CON_IMAGEN)


@pytest.mark.parametrize("pregunta,fuente", FUENTES_MANUAL)
def test_cada_cita_del_manual_aparece_literal(pregunta, fuente):
    cita = INDICE[fuente["entrada"]]["citas"][fuente["cita"]]
    pagina = PAGINAS.get(fuente["pagina_pdf"], "")
    assert cita_en_texto(fuente["texto"], cita["texto"]) or cita_en_texto(fuente["texto"], pagina), (
        f"{pregunta['id']}: la cita no está en {fuente['entrada']}[{fuente['cita']}] ni en la página {fuente['pagina_pdf']} del PDF"
    )
    assert (fuente["capitulo"], fuente["pagina"], fuente["pagina_pdf"]) == (cita["capitulo"], cita["impresa"], cita["pdf"])
    assert fuente["referencia"] == (
        f"Manual de Servicio a la Ciudadanía V3, capítulo {cita['capitulo']}, página {cita['impresa']}"
    )


def test_la_regla_de_citas_rechaza_una_cita_cambiada():
    """Control: si alguien cambia una palabra de una cita, la prueba de arriba la atrapa."""
    pregunta, fuente = FUENTES_MANUAL[0].values
    cita = INDICE[fuente["entrada"]]["citas"][fuente["cita"]]["texto"]
    cambiada = fuente["texto"].replace(" de ", " del ", 1) + " (y algo más)"
    assert not cita_en_texto(cambiada, cita)
    assert not cita_en_texto(cambiada, PAGINAS[fuente["pagina_pdf"]])


@pytest.mark.parametrize("pregunta", CON_IMAGEN, ids=lambda p: p["id"])
def test_cada_imagen_tiene_su_alt(pregunta):
    imagen = pregunta["imagen"]
    assert imagen["alt"].strip() and len(imagen["alt"]) <= 400
    assert imagen["url"] == f"/preguntas/{pregunta['id'].removeprefix('i-')}.webp"
    assert imagen["credito"] == "Imagen generada con IA (Gemini 3.1 Flash Image)"
    assert pregunta["enunciado"].startswith("Mira la escena:")


def test_las_preguntas_del_manual_no_traen_imagen():
    assert not any(p.get("imagen") for p in MANUAL)


def test_conteo_por_tipo_habilidad_y_grupo():
    assert 35 <= len(MANUAL) <= 45
    tipos = Counter(p["tipo"] for p in MANUAL)
    assert 0.25 <= tipos["verdadero_falso"] / len(MANUAL) <= 0.40  # cerca de un tercio
    habilidades = Counter(p["habilidad"] for p in TODAS)
    # Las diez tienen preguntas; las técnicas (las del Manual) al menos 7, y cada estratégica al menos 3.
    assert set(habilidades) == set(HABILIDADES), habilidades
    tecnicas = [h for h, d in DIMENSION_DE_HABILIDAD.items() if d == "tecnica"]
    assert all(habilidades[h] >= 7 for h in tecnicas), habilidades
    assert all(habilidades[h] >= 3 for h in ESTRATEGICAS), habilidades
    grupos = Counter(p["grupo"] for p in TODAS)
    assert set(grupos) == {"tecnica", "socioemocional", "estrategica"}
    assert len(CON_IMAGEN) == 8


def test_las_estrategicas_nuevas_son_tres_por_habilidad_y_citan_el_capitulo_I_o_sus_pautas():
    """Tres preguntas por habilidad estratégica, con verdadero/falso y opción múltiple, citando el Manual."""
    assert Counter(p["habilidad"] for p in ESTRATEGICAS_NUEVAS) == {h: 3 for h in ESTRATEGICAS}
    assert all(p["grupo"] == "estrategica" for p in ESTRATEGICAS_NUEVAS)
    for h in ESTRATEGICAS:
        tipos = {p["tipo"] for p in ESTRATEGICAS_NUEVAS if p["habilidad"] == h}
        assert tipos == {"verdadero_falso", "opcion_multiple"}, h
    assert {f["entrada"] for p in ESTRATEGICAS_NUEVAS for f in p["fuentes"]} >= {
        "I-competencia-orientacion-ciudadania", "I-competencia-trabajo-equipo",
        "I-competencia-aprendizaje-continuo", "I-competencia-adaptacion-cambio",
    }
    # Ninguna estratégica se queda sin habilidad: el motor tiene que poder actualizar su dominio.
    assert all(p["habilidad"] for p in TODAS if p["grupo"] == "estrategica")


def test_el_validador_de_ci_usa_las_mismas_diez_habilidades():
    """.github/scripts/validar_contratos.py lleva su propia copia (en CI solo está jsonschema)."""
    import importlib.util

    ruta = RAIZ / ".github" / "scripts" / "validar_contratos.py"
    spec = importlib.util.spec_from_file_location("validar_contratos_ci", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    assert modulo.DIMENSION_DE_HABILIDAD == DIMENSION_DE_HABILIDAD


def _normal(texto: str) -> str:
    return " ".join(unicodedata.normalize("NFC", texto).casefold().split())


def test_no_repite_las_preguntas_de_cursos_ejemplo():
    cursos = json.loads((DATOS / "cursos_ejemplo.json").read_text(encoding="utf-8"))["cursos"]
    existentes = {_normal(p["enunciado"]) for c in cursos for p in c["examen"]}
    assert len(existentes) == 25
    assert not existentes & {_normal(p["enunciado"]) for p in TODAS}

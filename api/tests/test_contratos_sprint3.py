"""Contratos del sprint 3: las reglas que no se ven en un ejemplo válido (preguntas, fuentes y notificaciones)."""

import copy
import json
import pathlib

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

CONTRATOS = pathlib.Path(__file__).resolve().parents[2] / "contratos"
SCHEMAS = {
    r.name.removesuffix(".schema.json"): json.loads(r.read_text(encoding="utf-8"))
    for r in (CONTRATOS / "schemas").glob("*.schema.json")
}
REGISTRO = Registry().with_resources((s["$id"], Resource.from_contents(s)) for s in SCHEMAS.values())


def errores(nombre: str, datos) -> list[str]:
    v = Draft202012Validator(SCHEMAS[nombre], registry=REGISTRO, format_checker=Draft202012Validator.FORMAT_CHECKER)
    return [e.message for e in v.iter_errors(datos)]


def ejemplo(nombre: str) -> dict:
    return json.loads((CONTRATOS / "ejemplos" / f"{nombre}.json").read_text(encoding="utf-8"))


def con(base: dict, **cambios) -> dict:
    return copy.deepcopy(base) | cambios


ADMIN = ejemplo("pregunta_admin")  # opcion_multiple, 4 opciones, correcta 1
NUEVA = ejemplo("nueva_pregunta")
VF = ["Verdadero", "Falso"]


def test_pregunta_es_lo_de_pregunta_admin_sin_la_respuesta():
    publica, admin = SCHEMAS["pregunta"]["properties"], SCHEMAS["pregunta_admin"]["properties"]
    assert all(admin[k] == v for k, v in publica.items())
    assert {"correcta", "explicacion", "fuentes"} <= set(admin) - set(publica)
    assert not errores("pregunta", {k: ADMIN[k] for k in publica if k in ADMIN})  # imagen es opcional
    assert errores("pregunta", ADMIN)  # con la correcta no cumple: additionalProperties


@pytest.mark.parametrize("nombre", ["pregunta_admin", "nueva_pregunta"])
@pytest.mark.parametrize(
    "cambios",
    [
        {"correcta": 4},  # 4 opciones: la última es la 3
        {"tipo": "verdadero_falso"},  # con 4 opciones
        {"tipo": "verdadero_falso", "opciones": ["Verdadero", "Falso", "No sé"], "correcta": 0},
        {"tipo": "verdadero_falso", "opciones": VF, "correcta": 2},
        {"opciones": ["a", "b", "c"], "correcta": 0},  # opcion_multiple pide 4 o 5
        {"opciones": ["a", "b", "c", "d", "e", "f"]},
        {"fuentes": []},
        {"grupo": "otro"},
    ],
)
def test_reglas_de_opciones_correcta_y_fuentes(nombre, cambios):
    base = ADMIN if nombre == "pregunta_admin" else NUEVA
    assert not errores(nombre, base)
    assert errores(nombre, con(base, **cambios))


def test_opcion_multiple_admite_5_opciones_y_verdadero_falso_2():
    assert not errores("pregunta_admin", con(ADMIN, opciones=["a", "b", "c", "d", "e"], correcta=4))
    assert not errores("pregunta_admin", con(ADMIN, tipo="verdadero_falso", opciones=VF, correcta=1))


def test_aprobada_solo_con_la_cita_verificada():
    assert errores("pregunta_admin", con(ADMIN, cita_verificada=False))
    assert not errores("pregunta_admin", con(ADMIN, cita_verificada=False, estado="borrador"))


def test_nueva_pregunta_no_trae_lo_que_pone_la_api():
    for campo, valor in (("id", "p-1"), ("origen", "ia"), ("cita_verificada", True), ("documento_id", None)):
        assert errores("nueva_pregunta", con(NUEVA, **{campo: valor})), campo
    assert errores("nueva_pregunta", con(NUEVA, estado="descartada"))


def test_cambio_pregunta_pide_al_menos_un_campo_y_revisa_lo_que_llega():
    assert errores("cambio_pregunta", {})
    assert not errores("cambio_pregunta", {"estado": "descartada"})
    assert not errores("cambio_pregunta", {"correcta": 4})  # sin opciones, la revisa la API con las guardadas
    assert errores("cambio_pregunta", {"opciones": ["a", "b", "c", "d"], "correcta": 4})
    assert errores("cambio_pregunta", {"tipo": "verdadero_falso", "opciones": ["a", "b", "c", "d"]})
    assert errores("cambio_pregunta", {"cita_verificada": True})


@pytest.mark.parametrize(
    ("fuente", "valida"),
    [
        ({"tipo": "manual", "referencia": "Manual V3, capítulo III, página 60", "texto": "Cita"}, True),
        ({"tipo": "manual", "referencia": "Manual V3, capítulo III, página 60"}, False),  # sin cita exacta
        ({"tipo": "manual", "referencia": "Manual V3", "texto": None}, False),
        ({"tipo": "documento", "referencia": "Doc", "texto": "Cita"}, False),  # sin documento_id
        ({"tipo": "documento", "referencia": "Doc", "texto": "Cita", "documento_id": "4d5e6f70-8192-4a3b-9c4d-5e6f7a8b9c0d"}, True),
        ({"tipo": "otra", "referencia": "OMS (2012), página 3", "detalle": {"tipo_original": "guia_oms"}}, True),
        ({"tipo": "web", "referencia": "x", "texto": "y"}, False),
        ({"tipo": "otra", "referencia": "x", "autor": "y"}, False),
    ],
)
def test_fuente(fuente, valida):
    assert (not errores("fuente", fuente)) is valida


@pytest.mark.parametrize(
    ("url", "valida"),
    [("/inicio", True), ("/", True), (None, True), ("//otro.sitio", False), ("/\\otro.sitio", False),
     ("https://otro.sitio", False), ("inicio", False)],
)
def test_notificacion_solo_lleva_rutas_internas(url, valida):
    assert (not errores("notificacion", con(ejemplo("notificacion"), url=url))) is valida


def test_preferencias_hora_de_bogota_de_0_a_23():
    base = ejemplo("preferencias_notificacion")
    assert not errores("preferencias_notificacion", con(base, hora_recordatorio=None))
    assert errores("preferencias_notificacion", con(base, hora_recordatorio=24))
    assert errores("preferencias_notificacion", {"push_activo": True})  # PUT manda las tres


def test_suscripcion_push_acepta_lo_que_da_el_navegador():
    base = ejemplo("suscripcion_push")
    assert not errores("suscripcion_push", {k: v for k, v in base.items() if k != "expirationTime"})
    assert errores("suscripcion_push", con(base, endpoint="http://push.ejemplo.test/1"))
    assert errores("suscripcion_push", con(base, keys={"p256dh": "abc"}))


def test_documento_hasta_200000_caracteres():
    assert not errores("nuevo_documento", {"titulo": "T", "texto": "a" * 200_000})
    assert errores("nuevo_documento", {"titulo": "T", "texto": "a" * 200_001})
    assert errores("nuevo_documento", {"titulo": "", "texto": "a"})

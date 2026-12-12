import json
import pathlib

from fastapi import FastAPI
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from pydantic import BaseModel

from app import errores
from app.errores import ErrorApi

ESQUEMA = json.loads((pathlib.Path(__file__).resolve().parents[2] / "contratos/schemas/error.schema.json").read_text())

app = FastAPI()
errores.registrar(app)


class Entrada(BaseModel):
    rol: str


@app.get("/prohibido")
def prohibido():
    raise ErrorApi("SIN_PERMISO")


@app.post("/eco")
def eco(e: Entrada):
    return e


cliente = TestClient(app)


def test_error_api_usa_el_formato_del_contrato():
    r = cliente.get("/prohibido")
    assert r.status_code == 403
    Draft202012Validator(ESQUEMA).validate(r.json())
    assert r.json()["error"]["codigo"] == "SIN_PERMISO"


def test_validacion_usa_el_formato_del_contrato():
    r = cliente.post("/eco", json={})
    assert r.status_code == 422
    Draft202012Validator(ESQUEMA).validate(r.json())
    assert r.json()["error"]["codigo"] == "VALIDACION"


def test_los_codigos_de_la_api_son_los_del_contrato():
    assert set(errores.MENSAJES) == set(ESQUEMA["properties"]["error"]["properties"]["codigo"]["enum"])


def test_no_disponible_es_503_y_reintentable():
    estado, mensaje, reintentable = errores.MENSAJES["NO_DISPONIBLE"]
    assert (estado, reintentable) == (503, True)
    assert mensaje == "El servicio no está disponible en este momento. Intenta en un momento."

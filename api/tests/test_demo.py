"""POST /v1/demo/sesion (HAC-10, SPEC §14). Supabase se simula con httpx.MockTransport: no hay red."""

import json
import logging
import pathlib

import httpx
import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from app.config import Config, config
from app.main import app
from app.routers import demo

SCHEMAS = pathlib.Path(__file__).resolve().parents[2] / "contratos" / "schemas"


def validar(nombre: str, datos: dict) -> None:
    esquema = json.loads((SCHEMAS / f"{nombre}.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator(esquema, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(datos)


CLAVE = "clave-demo-de-prueba-9f3k"
ANON = "llave-publica-de-prueba"
CFG = Config(
    _env_file=None,
    supabase_url="https://abc.supabase.co/",
    supabase_anon_key=ANON,
    demo_usuario_correo="usuario.demo@ejemplo.test",
    demo_admin_correo="admin.demo@ejemplo.test",
    demo_clave=CLAVE,
)
SESION_SUPABASE = {
    "access_token": "token-de-acceso-de-prueba",
    "token_type": "bearer",
    "expires_in": 3600,
    "expires_at": 1_800_000_000,
    "refresh_token": "refresco-de-prueba",
    "user": {"id": "0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d", "email": "admin.demo@ejemplo.test"},
}


class Supabase:
    """Supabase Auth simulado: guarda cada solicitud y responde lo que diga `responder`."""

    def __init__(self, responder=lambda req: httpx.Response(200, json=SESION_SUPABASE)):
        self.responder = responder
        self.pedidas: list[httpx.Request] = []

    def __call__(self, req: httpx.Request) -> httpx.Response:
        self.pedidas.append(req)
        return self.responder(req)


@pytest.fixture
def supabase() -> Supabase:
    return Supabase()


@pytest.fixture
def cliente(supabase):
    def cliente_falso():
        with httpx.Client(transport=httpx.MockTransport(supabase)) as c:
            yield c

    app.dependency_overrides[demo.cliente_http] = cliente_falso
    app.dependency_overrides[config] = lambda: CFG
    yield TestClient(app)
    app.dependency_overrides.clear()


def error(r, estado: int, codigo: str) -> dict:
    assert r.status_code == estado, r.text
    validar("error", r.json())
    assert r.json()["error"]["codigo"] == codigo
    return r.json()["error"]


@pytest.mark.parametrize(
    ("rol", "correo"), [("usuario", "usuario.demo@ejemplo.test"), ("admin", "admin.demo@ejemplo.test")]
)
def test_demo_devuelve_los_dos_tokens_y_nunca_la_clave(cliente, supabase, caplog, rol, correo):
    caplog.set_level(logging.DEBUG)
    r = cliente.post("/v1/demo/sesion", json={"rol": rol})  # sin Authorization
    assert r.status_code == 200, r.text
    validar("demo_sesion", r.json())
    assert r.json() == {"access_token": "token-de-acceso-de-prueba", "refresh_token": "refresco-de-prueba"}
    assert r.headers["cache-control"] == "no-store"
    assert CLAVE not in r.text
    assert CLAVE not in caplog.text

    [pedida] = supabase.pedidas
    assert pedida.method == "POST"
    assert str(pedida.url) == "https://abc.supabase.co/auth/v1/token?grant_type=password"
    assert pedida.headers["apikey"] == ANON
    assert "authorization" not in pedida.headers
    assert json.loads(pedida.content) == {"email": correo, "password": CLAVE}


@pytest.mark.parametrize(
    "cuerpo",
    [{"rol": "superadmin"}, {"rol": "ADMIN"}, {}, {"rol": "admin", "clave": "x"}, {"rol": None}, []],
)
def test_entrada_invalida_422_en_formato_del_contrato(cliente, supabase, cuerpo):
    error(cliente.post("/v1/demo/sesion", json=cuerpo), 422, "VALIDACION")
    assert supabase.pedidas == []


def test_sin_cuerpo_422(cliente, supabase):
    error(cliente.post("/v1/demo/sesion"), 422, "VALIDACION")
    assert supabase.pedidas == []


@pytest.mark.parametrize(
    "falta", ["supabase_url", "supabase_anon_key", "demo_clave", "demo_admin_correo"],
)
def test_sin_variables_configuradas_no_esta_disponible(cliente, supabase, falta):
    app.dependency_overrides[config] = lambda: CFG.model_copy(update={falta: ""})
    cuerpo = error(cliente.post("/v1/demo/sesion", json={"rol": "admin"}), 503, "NO_DISPONIBLE")
    assert cuerpo["mensaje"] == "La demo no está disponible en este momento."
    assert cuerpo["reintentable"] is True
    assert supabase.pedidas == []


def test_falta_solo_el_correo_del_admin_y_el_usuario_si_entra(cliente, supabase):
    app.dependency_overrides[config] = lambda: CFG.model_copy(update={"demo_admin_correo": ""})
    assert cliente.post("/v1/demo/sesion", json={"rol": "usuario"}).status_code == 200


def responde(estado: int, cuerpo=None, **kwargs):
    return lambda req: httpx.Response(estado, json=cuerpo, **kwargs)


def falla_de_red(req: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("sin conexión", request=req)


def tarda(req: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout("tardó", request=req)


@pytest.mark.parametrize(
    "responder",
    [
        responde(400, {"error": "invalid_grant", "error_description": f"Invalid login credentials {CLAVE}"}),
        responde(401, {"msg": "Invalid API key"}),
        responde(500, {"msg": "Database error querying schema"}),
        responde(200, {"access_token": "solo-uno"}),
        responde(200, {"access_token": "", "refresh_token": "r"}),
        responde(200, {"access_token": 123, "refresh_token": "r"}),
        responde(200, ["no", "es", "un", "objeto"]),
        lambda req: httpx.Response(200, text="<html>no es json</html>"),
        falla_de_red,
        tarda,
    ],
)
def test_si_supabase_falla_no_esta_disponible_sin_detalles(cliente, supabase, caplog, responder):
    caplog.set_level(logging.DEBUG)
    supabase.responder = responder
    cuerpo = error(cliente.post("/v1/demo/sesion", json={"rol": "usuario"}), 503, "NO_DISPONIBLE")
    assert cuerpo["mensaje"] == "La demo no está disponible en este momento."
    assert cuerpo["reintentable"] is True
    assert len(supabase.pedidas) == 1
    assert "la demo usuario" in caplog.text  # queda un aviso para quien opera la API...
    assert CLAVE not in caplog.text  # ...sin la clave
    assert "Invalid" not in caplog.text and "Database" not in caplog.text  # el detalle de Supabase no se registra


def test_si_supabase_limita_responde_limite(cliente, supabase):
    supabase.responder = responde(429, {"msg": "Request rate limit reached"})
    cuerpo = error(cliente.post("/v1/demo/sesion", json={"rol": "admin"}), 429, "LIMITE")
    assert cuerpo["reintentable"] is True


def test_cliente_http_real_tiene_tiempo_limite():
    gen = demo.cliente_http()
    c = next(gen)
    try:
        assert c.timeout == httpx.Timeout(demo.TIEMPO_S)
    finally:
        gen.close()
    assert c.is_closed


def test_la_ruta_no_exige_token_y_esta_en_openapi():
    rutas = TestClient(app).get("/openapi.json").json()["paths"]
    assert "security" not in rutas["/v1/demo/sesion"]["post"]
    assert set(rutas["/v1/admin/usuarios/{id}"]) == {"patch"}
    assert set(rutas["/v1/admin/usuarios"]) == {"get"}

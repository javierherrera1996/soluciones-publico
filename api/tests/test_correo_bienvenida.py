"""Correo de bienvenida: plantilla, a quién se envía y cuándo (PUT /v1/yo/registro).

Sin red: Resend se reemplaza con `httpx.MockTransport`. Los correos son @ejemplo.test; como `.test` es un dominio
reservado (que nunca se envía), las pruebas del envío lo permiten con el fixture `permitir_test`.
"""

import json
import logging
import re
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from test_practica import ADMIN, USUARIO, ok
from test_registro import AHORA, USUARIO_DEMO, _repo, completo

from app.auth import usuario_actual
from app.config import Config
from app.correo import envio
from app.correo.bienvenida import BOTON, NO_EVALUA, PASOS, PIE_DATOS, PIE_MOTIVO, QUE_ES, armar_bienvenida
from app.correo.envio import URL_RESEND, Enviador, destino_valido, enviador_correo
from app.main import app
from app.registro.repositorio import FilaRegistro, repositorio_registro
from app.routers.registro import ahora_utc

APP_URL = "https://confia.ejemplo.test"
LLAVE = "re_llave_de_prueba"


# Plantilla ----------------------------------------------------------------------------------------------------------


def test_plantilla_con_nombre_saluda_solo_con_el_primero():
    c = armar_bienvenida("Laura Gómez", APP_URL)
    assert c.asunto == "Te damos la bienvenida a ConfiApp, Laura"
    assert "¡Hola, Laura!" in c.html and "¡Hola, Laura!" in c.texto
    assert "Gómez" not in c.asunto + c.html + c.texto  # el apellido no hace falta y no viaja


@pytest.mark.parametrize("nombre", [None, "", "   "])
def test_plantilla_sin_nombre(nombre):
    c = armar_bienvenida(nombre, APP_URL)
    assert c.asunto == "Te damos la bienvenida a ConfiApp"
    assert "¡Hola!" in c.html and "¡Hola!" in c.texto


def test_plantilla_tiene_todo_el_contenido_en_html_y_en_texto():
    c = armar_bienvenida("Laura", APP_URL)
    for parte in (QUE_ES, BOTON, NO_EVALUA, PIE_MOTIVO, PIE_DATOS, *(titulo for titulo, _ in PASOS)):
        assert parte in c.texto, parte
        assert parte in c.html.replace("&laquo;", "«"), parte
    assert f'href="{APP_URL}"' in c.html and f"{BOTON}: {APP_URL}" in c.texto
    assert "5 minutos" in QUE_ES and "Manual de Servicio a la Ciudadanía" in QUE_ES
    assert [t for t, _ in PASOS] == [
        "Haz tu sesión de hoy", "Pregúntale a la IA un caso difícil", "Activa el recordatorio diario",
    ]


def test_plantilla_compatible_con_clientes_de_correo():
    html = armar_bienvenida("Laura", APP_URL).html
    assert "max-width:560px" in html and "<table" in html
    assert "<img" not in html and "<style" not in html and "<script" not in html and "<link" not in html
    assert "url(" not in html  # sin imágenes de fondo
    assert '<span style="color:#001B6B;">Confi</span><span style="color:#3A8DDE;">App</span>' in html
    # Toda la letra en Verdana (en Arial, «ConfiApp» se lee «ConflA»).
    familias = set(re.findall(r"font-family:([^;\"]+)", html))
    assert familias == {"Verdana, Geneva, sans-serif"} and "Arial" not in html
    # La única dirección externa es la de la app.
    assert html.count("http") == html.count(APP_URL)


def test_plantilla_escapa_el_nombre_y_la_url():
    c = armar_bienvenida('<b>Ana</b>"x" Pérez', 'https://app.ejemplo.test/?a="1"&b=<2>')
    assert "<b>Ana</b>" not in c.html and "&lt;b&gt;Ana&lt;/b&gt;&quot;x&quot;" in c.html
    assert 'a="1"' not in c.html and "a=&quot;1&quot;&amp;b=&lt;2&gt;" in c.html
    assert c.asunto == 'Te damos la bienvenida a ConfiApp, <b>Ana</b>"x"'  # el asunto es texto plano


# A quién ------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("correo", "valido"),
    [
        ("laura.gomez@entidad.gov.co", True),
        ("  laura@Entidad.Gov.Co  ", True),
        ("laura@ejemplo.test", False),
        ("laura@algo.EXAMPLE", False),
        ("laura@example.com", False),
        ("laura@sub.example.org", False),
        ("laura@nada.invalid", False),
        ("laura@localhost", False),
        ("laura@app.localhost", False),
        ("", False),
        (None, False),
        ("sin-arroba", False),
        ("a@b@c.co", False),
        ("@entidad.gov.co", False),
        ("laura @entidad.gov.co", False),
    ],
)
def test_destino_valido(correo, valido):
    assert destino_valido(correo) is valido


# Cuándo (PUT /v1/yo/registro) ---------------------------------------------------------------------------------------


class Resend:
    """Resend simulado: guarda cada solicitud y responde lo que se le pida."""

    def __init__(self, estado: int = 200, falla: Exception | None = None):
        self.solicitudes: list[httpx.Request] = []
        self.estado, self.falla = estado, falla

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.solicitudes.append(request)
        if self.falla:
            raise self.falla
        return httpx.Response(self.estado, json={"id": "correo-de-prueba"})

    def cuerpos(self) -> list[dict]:
        return [json.loads(s.content) for s in self.solicitudes]


@pytest.fixture
def permitir_test(monkeypatch):
    monkeypatch.setattr(envio, "DOMINIOS_RESERVADOS", tuple(d for d in envio.DOMINIOS_RESERVADOS if d != "test"))


@pytest.fixture
def repo():
    return _repo(USUARIO, USUARIO_DEMO, ADMIN)


@pytest.fixture(autouse=True)
def limpiar():
    yield
    app.dependency_overrides.clear()


def cliente(repo, perfil, resend: Resend, llave: str = LLAVE) -> TestClient:
    enviador = Enviador(
        llave=llave, remitente="ConfiApp <no-responder@ejemplo.test>", app_url=APP_URL,
        transporte=httpx.MockTransport(resend),
    )
    app.dependency_overrides[usuario_actual] = lambda: perfil
    app.dependency_overrides[repositorio_registro] = lambda: repo
    app.dependency_overrides[ahora_utc] = lambda: AHORA
    app.dependency_overrides[enviador_correo] = lambda: enviador
    return TestClient(app)


def test_envia_en_la_primera_transicion_solo_correo_y_primer_nombre(repo, permitir_test):
    resend = Resend()
    r = ok(cliente(repo, USUARIO, resend).put("/v1/yo/registro", json=completo()), "registro")
    assert r["registro_completo"] is True
    [solicitud] = resend.solicitudes
    assert str(solicitud.url) == URL_RESEND and solicitud.method == "POST"
    assert solicitud.headers["authorization"] == f"Bearer {LLAVE}"
    [cuerpo] = resend.cuerpos()
    assert set(cuerpo) == {"from", "to", "subject", "html", "text"}  # nada más viaja a Resend
    assert cuerpo["to"] == [USUARIO.correo] and cuerpo["from"] == "ConfiApp <no-responder@ejemplo.test>"
    assert cuerpo["subject"] == "Te damos la bienvenida a ConfiApp, Laura"
    enviado = json.dumps(cuerpo, ensure_ascii=False)
    for dato in ("Gómez", "Secretaría de Movilidad", "presencial", str(USUARIO.id)):
        assert dato not in enviado, dato


def test_no_reenvia_al_guardar_otra_vez_ni_al_retirar_y_volver_a_autorizar(repo, permitir_test):
    resend = Resend()
    c = cliente(repo, USUARIO, resend)
    ok(c.put("/v1/yo/registro", json=completo()), "registro")
    ok(c.put("/v1/yo/registro", json=completo(nombre="Laura M. Gómez")), "registro")
    ok(c.post("/v1/yo/registro/retirar"), "registro")
    r = ok(c.put("/v1/yo/registro", json=completo()), "registro")
    assert r["registro_completo"] is True
    assert len(resend.solicitudes) == 1


def test_no_envia_si_guarda_sin_autorizar(repo, permitir_test):
    resend = Resend()
    ok(cliente(repo, USUARIO, resend).put("/v1/yo/registro", json=completo(autoriza=False, version_texto=None)),
       "registro")
    assert resend.solicitudes == []


def test_no_envia_sin_llave(repo, permitir_test):
    resend = Resend()
    r = ok(cliente(repo, USUARIO, resend, llave="").put("/v1/yo/registro", json=completo()), "registro")
    assert r["registro_completo"] is True and resend.solicitudes == []


def test_no_envia_a_la_cuenta_demo(repo, permitir_test):
    resend = Resend()
    r = ok(cliente(repo, USUARIO_DEMO, resend).put("/v1/yo/registro", json=completo(nombre="Cuenta demo")), "registro")
    assert r["registro_completo"] is True and resend.solicitudes == []


def test_no_envia_a_dominios_reservados(repo):
    resend = Resend()  # sin `permitir_test`: @ejemplo.test es reservado
    r = ok(cliente(repo, USUARIO, resend).put("/v1/yo/registro", json=completo()), "registro")
    assert r["registro_completo"] is True and resend.solicitudes == []


def test_no_envia_a_quien_no_tiene_correo(repo, permitir_test):
    repo.perfiles[USUARIO.id] = FilaRegistro("Laura Gómez", "", None, None, None)
    resend = Resend()
    r = cliente(repo, USUARIO, resend).put("/v1/yo/registro", json=completo())
    assert r.status_code == 200 and r.json()["registro_completo"] is True  # el contrato exige correo; aquí no aplica
    assert resend.solicitudes == []


@pytest.mark.parametrize(
    "resend", [Resend(estado=500), Resend(estado=422), Resend(falla=httpx.ConnectTimeout("lento"))],
    ids=["error_500", "rechazo_422", "sin_respuesta"],
)
def test_un_fallo_de_resend_no_rompe_el_registro_y_solo_queda_en_el_log(repo, permitir_test, resend, caplog):
    with caplog.at_level(logging.WARNING, logger="app.correo.envio"):
        r = ok(cliente(repo, USUARIO, resend).put("/v1/yo/registro", json=completo()), "registro")
    assert r["registro_completo"] is True and len(repo.constancia) == 1 and repo.confirmaciones == 1
    assert len(resend.solicitudes) == 1
    assert "correo de bienvenida" in caplog.text
    assert USUARIO.correo not in caplog.text and LLAVE not in caplog.text


# Configuración ------------------------------------------------------------------------------------------------------


def test_variables_nuevas_con_sus_valores_por_defecto(monkeypatch):
    for variable in ("RESEND_API_KEY", "CORREO_REMITENTE", "APP_URL"):
        monkeypatch.delenv(variable, raising=False)
    cfg = Config(_env_file=None)
    assert cfg.resend_api_key == ""
    assert cfg.correo_remitente == "ConfiApp <no-responder@confia.javierherreraai.com>"
    assert cfg.app_url == "https://cuidadores-play.vercel.app"
    monkeypatch.setenv("APP_URL", APP_URL)
    assert Config(_env_file=None).app_url == APP_URL


def test_estan_en_env_example():
    ejemplo = (Path(__file__).resolve().parents[1] / ".env.example").read_text(encoding="utf-8")
    assert "\nRESEND_API_KEY=\n" in ejemplo
    assert '\nCORREO_REMITENTE="ConfiApp <no-responder@confia.javierherreraai.com>"\n' in ejemplo
    assert "\nAPP_URL=https://cuidadores-play.vercel.app\n" in ejemplo

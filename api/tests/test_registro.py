"""Registro y autorización de datos: GET/PUT /v1/yo/registro y POST /v1/yo/registro/retirar.

Sin base: `usuario_actual`, el repositorio y el reloj se reemplazan con `app.dependency_overrides`. Cada salida se
valida contra `contratos/schemas/registro.schema.json`.
"""

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from test_practica import ADMIN, ADMIN_DEMO, USUARIO, cumple, error, ok

from app.auth import usuario_actual
from app.correo.envio import Enviador, enviador_correo
from app.main import app
from app.registro import texto_autorizacion as texto
from app.registro.repositorio import FilaRegistro, UltimaAutorizacion, repositorio_registro
from app.routers.registro import ahora_utc

AHORA = datetime(2026, 12, 13, 14, 0, tzinfo=UTC)
USUARIO_DEMO = USUARIO.model_copy(
    update={
        "id": UUID("9c8b7a6d-5e4f-4a3b-8c2d-1e0f9a8b7c6d"), "correo": "usuario.demo@ejemplo.test", "es_demo": True,
        "nombre": None, "entidad": None, "proveedor": "email",
    }
)
ENTIDADES = ["Secretaría General", "Secretaría de Movilidad", "Secretaría de Salud"]


@dataclass
class Fila:
    perfil_id: UUID
    version_texto: str
    acepta: bool
    user_agent: str | None
    creado: datetime


@dataclass
class RepoRegistroFalso:
    perfiles: dict[UUID, FilaRegistro] = field(default_factory=dict)
    constancia: list[Fila] = field(default_factory=list)
    confirmaciones: int = 0
    reloj: datetime = AHORA

    def leer(self, perfil_id):
        return self.perfiles.get(perfil_id)

    def ultima_autorizacion(self, perfil_id):
        filas = [f for f in self.constancia if f.perfil_id == perfil_id]
        return UltimaAutorizacion(filas[-1].acepta, filas[-1].version_texto, filas[-1].creado) if filas else None

    def autorizo_alguna_vez(self, perfil_id):
        return any(f.perfil_id == perfil_id and f.acepta for f in self.constancia)

    def guardar(self, perfil_id, nombre, entidad, canal, completo_en):
        self.perfiles[perfil_id] = replace(
            self.perfiles[perfil_id], nombre=nombre, entidad=entidad, canal=canal, registro_completo_en=completo_en
        )

    def quitar_completo(self, perfil_id):
        self.perfiles[perfil_id] = replace(self.perfiles[perfil_id], registro_completo_en=None)

    def agregar_autorizacion(self, perfil_id, version, acepta, user_agent):
        self.reloj += timedelta(minutes=1)
        self.constancia.append(Fila(perfil_id, version, acepta, user_agent, self.reloj))

    def entidades(self):
        return list(ENTIDADES)

    def confirmar(self):
        self.confirmaciones += 1


def _repo(*perfiles) -> RepoRegistroFalso:
    return RepoRegistroFalso(
        perfiles={p.id: FilaRegistro(p.nombre, p.correo, None, None, None) for p in perfiles}
    )


@pytest.fixture
def repo():
    return _repo(USUARIO, USUARIO_DEMO, ADMIN)


def cliente(repo, perfil) -> TestClient:
    app.dependency_overrides[usuario_actual] = lambda: perfil
    app.dependency_overrides[repositorio_registro] = lambda: repo
    app.dependency_overrides[ahora_utc] = lambda: AHORA
    app.dependency_overrides[enviador_correo] = lambda: Enviador(llave="", remitente="", app_url="")  # sin correo
    return TestClient(app)


@pytest.fixture(autouse=True)
def limpiar():
    yield
    app.dependency_overrides.clear()


def completo(**cambios):
    return {"nombre": "Laura Gómez", "entidad": "Secretaría de Movilidad", "canal": "presencial", "autoriza": True,
            "version_texto": texto.VERSION, **cambios}


def test_los_ejemplos_de_entrada_cumplen_el_contrato():
    cumple("registro_entrada", completo())
    cumple("registro_entrada", {"nombre": "Laura", "autoriza": False})


def test_get_empieza_pendiente_con_el_nombre_del_perfil_el_texto_vigente_y_las_entidades(repo):
    r = ok(cliente(repo, USUARIO).get("/v1/yo/registro"), "registro")
    assert r["nombre"] == "Laura Gómez" and r["correo"] == USUARIO.correo
    assert r["entidad"] == USUARIO.entidad  # mientras no declare otra, la de su servidor
    assert r["autoriza"] is False and r["registro_completo"] is False and r["version_texto"] is None
    assert r["texto"]["version"] == texto.VERSION
    assert "Secretaría General" in r["texto"]["responsable"]
    for palabra in ("nombre", "correo", "entidad", "canal", "agregada", "evaluar"):
        assert palabra in r["texto"]["completo"]
    for derecho in ("conocer", "actualizar", "rectificar", "suprimir"):
        assert derecho in r["texto"]["completo"]
    assert r["entidades"] == [*ENTIDADES, "Otra entidad"]


def test_put_con_autorizacion_completa_el_registro_y_deja_constancia(repo):
    c = cliente(repo, USUARIO)
    r = ok(c.put("/v1/yo/registro", json=completo(), headers={"User-Agent": "Navegador/1.0 " + "x" * 400}), "registro")
    assert r["registro_completo"] is True and r["autoriza"] is True and r["version_texto"] == texto.VERSION
    assert (r["nombre"], r["entidad"], r["canal"]) == ("Laura Gómez", "Secretaría de Movilidad", "presencial")
    assert repo.perfiles[USUARIO.id].registro_completo_en == AHORA
    [fila] = repo.constancia
    assert fila.acepta is True and fila.version_texto == texto.VERSION
    assert fila.user_agent.startswith("Navegador/1.0") and len(fila.user_agent) == 300
    assert repo.confirmaciones == 1

    # Guardar otra vez con la misma respuesta no repite la constancia ni cambia la fecha del registro.
    ok(c.put("/v1/yo/registro", json=completo(nombre="Laura M. Gómez")), "registro")
    assert len(repo.constancia) == 1
    assert repo.perfiles[USUARIO.id].nombre == "Laura M. Gómez"
    assert repo.perfiles[USUARIO.id].registro_completo_en == AHORA


def test_put_sin_autorizar_guarda_los_datos_pero_el_registro_queda_pendiente(repo):
    r = ok(cliente(repo, USUARIO).put("/v1/yo/registro", json=completo(autoriza=False, version_texto=None)), "registro")
    assert r["registro_completo"] is False and r["autoriza"] is False
    assert r["canal"] == "presencial" and repo.constancia == []


def test_autorizar_exige_la_version_vigente_del_texto(repo):
    c = cliente(repo, USUARIO)
    error(c.put("/v1/yo/registro", json=completo(version_texto="2020-01-01")), 422, "VALIDACION")
    error(c.put("/v1/yo/registro", json=completo(version_texto=None)), 422, "VALIDACION")
    assert repo.constancia == [] and repo.confirmaciones == 0


@pytest.mark.parametrize(
    "nombre",
    ["L", "x" * 81, "laura@ejemplo.test", "Laura 1020304050", "C.C. 52.123.456", "Laura 3"],
)
def test_nombre_invalido(repo, nombre):
    error(cliente(repo, USUARIO).put("/v1/yo/registro", json=completo(nombre=nombre)), 422, "VALIDACION")


def test_nombre_se_limpia_y_entidad_fuera_de_la_lista_no_pasa(repo):
    c = cliente(repo, USUARIO)
    r = ok(c.put("/v1/yo/registro", json=completo(nombre="  María   José  Peña ")), "registro")
    assert r["nombre"] == "María José Peña"
    ok(c.put("/v1/yo/registro", json=completo(entidad="Otra entidad")), "registro")
    error(c.put("/v1/yo/registro", json=completo(entidad="Entidad inventada")), 422, "VALIDACION")
    error(c.put("/v1/yo/registro", json=completo(canal="ventanilla")), 422, "VALIDACION")
    error(c.put("/v1/yo/registro", json={**completo(), "perfil_id": str(ADMIN.id)}), 422, "VALIDACION")


def test_retirar_agrega_una_fila_y_nunca_sobrescribe_el_historial(repo):
    c = cliente(repo, USUARIO)
    ok(c.put("/v1/yo/registro", json=completo()), "registro")
    r = ok(c.post("/v1/yo/registro/retirar"), "registro")
    assert r["autoriza"] is False and r["registro_completo"] is False and r["autorizado_en"] is not None
    assert [f.acepta for f in repo.constancia] == [True, False]
    assert repo.perfiles[USUARIO.id].registro_completo_en is None

    # Retirar de nuevo no agrega nada; volver a autorizar agrega una tercera fila.
    ok(c.post("/v1/yo/registro/retirar"), "registro")
    assert len(repo.constancia) == 2
    r = ok(c.put("/v1/yo/registro", json=completo()), "registro")
    assert r["registro_completo"] is True
    assert [f.acepta for f in repo.constancia] == [True, False, True]


def test_put_con_autoriza_false_tras_autorizar_es_un_retiro(repo):
    c = cliente(repo, USUARIO)
    ok(c.put("/v1/yo/registro", json=completo()), "registro")
    ok(c.put("/v1/yo/registro", json=completo(autoriza=False)), "registro")
    assert [f.acepta for f in repo.constancia] == [True, False]


def test_si_cambia_la_version_del_texto_vuelve_a_quedar_pendiente(repo):
    c = cliente(repo, USUARIO)
    ok(c.put("/v1/yo/registro", json=completo()), "registro")
    repo.constancia[-1].version_texto = "2026-01-01"
    r = ok(c.get("/v1/yo/registro"), "registro")
    assert r["autoriza"] is False and r["registro_completo"] is False and r["version_texto"] == "2026-01-01"


def test_cada_quien_solo_lo_suyo_el_admin_no_y_la_demo_si(repo):
    for metodo, ruta, cuerpo in (
        ("get", "/v1/yo/registro", None),
        ("put", "/v1/yo/registro", completo()),
        ("post", "/v1/yo/registro/retirar", None),
    ):
        for admin in (ADMIN, ADMIN_DEMO):
            error(cliente(repo, admin).request(metodo, ruta, json=cuerpo), 403, "SIN_PERMISO")
    assert repo.constancia == []

    r = ok(cliente(repo, USUARIO_DEMO).put("/v1/yo/registro", json=completo(nombre="Cuenta demo")), "registro")
    assert r["registro_completo"] is True and r["correo"] == "usuario.demo@ejemplo.test"
    assert repo.perfiles[USUARIO.id].nombre == "Laura Gómez"  # no tocó a nadie más
    assert {f.perfil_id for f in repo.constancia} == {USUARIO_DEMO.id}


def test_sin_token_401():
    app.dependency_overrides.clear()
    error(TestClient(app).get("/v1/yo/registro"), 401, "NO_AUTENTICADO")

"""API de admin (HAC-9, SPEC §5.1 y §14). Sin red ni Postgres: quien entra se reemplaza con
dependency_overrides y la base es SQLite en memoria con las tablas del SPEC §4 que se usan."""

import json
import pathlib
from datetime import date
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from sqlalchemy import create_engine, func, select
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.admin import datos
from app.auth import usuario_actual
from app.db import modelos as m
from app.db.sesion import obtener_sesion
from app.esquemas import Perfil
from app.main import app

SCHEMAS = pathlib.Path(__file__).resolve().parents[2] / "contratos" / "schemas"
_TODOS = [json.loads(r.read_text(encoding="utf-8")) for r in SCHEMAS.glob("*.schema.json")]
_REGISTRO = Registry().with_resources((s["$id"], Resource.from_contents(s)) for s in _TODOS)


def validar(nombre: str, datos_: dict) -> None:
    """Valida contra contratos/schemas/<nombre>.schema.json, con sus $ref y sus formatos."""
    esquema = json.loads((SCHEMAS / f"{nombre}.schema.json").read_text(encoding="utf-8"))
    formatos = Draft202012Validator.FORMAT_CHECKER
    Draft202012Validator(esquema, registry=_REGISTRO, format_checker=formatos).validate(datos_)


ENTIDAD = UUID("e0000000-0000-4000-8000-000000000001")
S_LAURA = UUID("50000000-0000-4000-8000-000000000001")
S_ANA = UUID("50000000-0000-4000-8000-000000000002")
S_ANON = UUID("50000000-0000-4000-8000-000000000003")

LAURA = Perfil(
    id=UUID("1f0c6c1e-7a52-4c1b-9d8e-2b6a1d3c4e5f"), correo="laura.gomez@ejemplo.test", nombre="Laura Gómez",
    rol="usuario", proveedor="google", es_demo=False, entidad="Secretaría de Movilidad",
)
ANA = Perfil(  # nombre en minúscula: el orden no distingue mayúsculas
    id=UUID("2a2a2a2a-0000-4000-8000-000000000002"), correo="ana.diaz@ejemplo.test", nombre="ana Díaz",
    rol="usuario", proveedor="azure", es_demo=False, entidad=None,
)
SIN_NOMBRE = Perfil(
    id=UUID("3b3b3b3b-0000-4000-8000-000000000003"), correo="anonimo_1@ejemplo.test", nombre=None,
    rol="usuario", proveedor="azure", es_demo=False, entidad=None,
)
MARTA = Perfil(
    id=UUID("6b8e2f4a-1c3d-4e5f-8a9b-0c1d2e3f4a5b"), correo="marta.ruiz@ejemplo.test", nombre="Marta Ruiz",
    rol="admin", proveedor="azure", es_demo=False, entidad=None,
)
CARLOS = Perfil(
    id=UUID("4c4c4c4c-0000-4000-8000-000000000004"), correo="carlos.perez@ejemplo.test", nombre="Carlos Pérez",
    rol="admin", proveedor="google", es_demo=False, entidad=None,
)
SIN_NOMBRE_ADMIN = Perfil(
    id=UUID("5d5d5d5d-0000-4000-8000-000000000005"), correo="sin.nombre@ejemplo.test", nombre=None,
    rol="admin", proveedor="azure", es_demo=False, entidad=None,
)
ADMIN_DEMO = Perfil(
    id=UUID("0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d"), correo="admin.demo@ejemplo.test", nombre="Admin demo",
    rol="admin", proveedor="email", es_demo=True, entidad=None,
)
NO_EXISTE = UUID("9d9d9d9d-0000-4000-8000-000000000000")


def _sembrar(sesion: Session) -> None:
    sesion.add(m.Entidad(id=ENTIDAD, nombre="Secretaría de Movilidad"))
    sesion.add_all([
        m.Servidor(id=S_LAURA, alias="Laura", entidad_id=ENTIDAD),
        m.Servidor(id=S_ANA, alias="ana"),
        m.Servidor(id=S_ANON, alias="Servidor"),
    ])
    sesion.add_all([
        m.Juego(servidor_id=S_LAURA, racha=12, ultima_practica=date(2026, 12, 12), xp_total=340),
        m.Juego(servidor_id=S_ANA, racha=0),
        m.Juego(servidor_id=S_ANON, racha=3, ultima_practica=date(2026, 12, 10)),
    ])
    servidores = {LAURA.id: S_LAURA, ANA.id: S_ANA, SIN_NOMBRE.id: S_ANON}
    for p in (LAURA, ANA, SIN_NOMBRE, MARTA, CARLOS, SIN_NOMBRE_ADMIN, ADMIN_DEMO):
        sesion.add(m.Perfil(**p.model_dump(exclude={"entidad"}), servidor_id=servidores.get(p.id)))
    sesion.commit()


@pytest.fixture
def motor():
    motor = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    tablas = [m.Entidad.__table__, m.Servidor.__table__, m.Perfil.__table__, m.Juego.__table__]
    m.Base.metadata.create_all(motor, tables=tablas)
    with Session(motor) as sesion:
        _sembrar(sesion)
    return motor


@pytest.fixture
def cliente(motor):
    def sesion_prueba():
        with Session(motor) as sesion:
            yield sesion

    app.dependency_overrides[obtener_sesion] = sesion_prueba
    yield TestClient(app)
    app.dependency_overrides.clear()


def como(perfil: Perfil) -> None:
    app.dependency_overrides[usuario_actual] = lambda: perfil


def error(r, estado: int, codigo: str) -> dict:
    assert r.status_code == estado, r.text
    validar("error", r.json())
    assert r.json()["error"]["codigo"] == codigo
    return r.json()["error"]


def correos(r) -> list[str]:
    return [u["perfil"]["correo"] for u in r.json()["usuarios"]]


CONTEO = {"todos": 7, "admin": 4, "usuario": 3}


# Permisos ---------------------------------------------------------------------------------


def test_sin_token_401(cliente):
    error(cliente.get("/v1/admin/usuarios"), 401, "NO_AUTENTICADO")
    error(cliente.patch(f"/v1/admin/usuarios/{LAURA.id}", json={"rol": "admin"}), 401, "NO_AUTENTICADO")


def test_usuario_no_entra_a_admin_403(cliente):
    como(LAURA)
    error(cliente.get("/v1/admin/usuarios"), 403, "SIN_PERMISO")
    error(cliente.patch(f"/v1/admin/usuarios/{ANA.id}", json={"rol": "admin"}), 403, "SIN_PERMISO")


def test_admin_demo_puede_listar(cliente):
    como(ADMIN_DEMO)
    r = cliente.get("/v1/admin/usuarios")
    assert r.status_code == 200, r.text
    validar("lista_usuarios", r.json())
    assert r.json()["conteo"] == CONTEO


def test_admin_demo_no_cambia_roles_403(cliente, motor):
    como(ADMIN_DEMO)
    cuerpo = error(cliente.patch(f"/v1/admin/usuarios/{LAURA.id}", json={"rol": "admin"}), 403, "SIN_PERMISO")
    assert cuerpo["mensaje"] == "La cuenta demo solo puede mirar, no cambiar."
    with Session(motor) as s:
        assert s.get(m.Perfil, LAURA.id).rol == "usuario"


def test_admin_no_cambia_su_propio_rol_403(cliente, motor):
    como(MARTA)
    cuerpo = error(cliente.patch(f"/v1/admin/usuarios/{MARTA.id}", json={"rol": "usuario"}), 403, "SIN_PERMISO")
    assert cuerpo["mensaje"] == "No puedes cambiar tu propio rol."
    with Session(motor) as s:
        assert s.get(m.Perfil, MARTA.id).rol == "admin"


# GET /v1/admin/usuarios --------------------------------------------------------------------


def test_admin_lista_a_todos_en_orden(cliente):
    como(MARTA)
    r = cliente.get("/v1/admin/usuarios")
    assert r.status_code == 200, r.text
    validar("lista_usuarios", r.json())
    # Admins primero; luego por nombre sin distinguir mayúsculas; sin nombre al final.
    assert correos(r) == [
        "admin.demo@ejemplo.test",
        "carlos.perez@ejemplo.test",
        "marta.ruiz@ejemplo.test",
        "sin.nombre@ejemplo.test",
        "ana.diaz@ejemplo.test",
        "laura.gomez@ejemplo.test",
        "anonimo_1@ejemplo.test",
    ]
    assert r.json()["conteo"] == CONTEO


def test_cada_persona_trae_perfil_racha_y_ultima_practica(cliente):
    como(MARTA)
    usuarios = {u["perfil"]["correo"]: u for u in cliente.get("/v1/admin/usuarios").json()["usuarios"]}
    assert usuarios[LAURA.correo] == {
        "perfil": LAURA.model_dump(mode="json"), "racha": 12, "ultima_practica": "2026-12-12",
        "registro_completo": False,
    }
    assert usuarios[ANA.correo] == {
        "perfil": ANA.model_dump(mode="json"), "racha": 0, "ultima_practica": None, "registro_completo": False,
    }
    # Sin servidor: racha y última práctica en null.
    assert usuarios[MARTA.correo] == {
        "perfil": MARTA.model_dump(mode="json"), "racha": None, "ultima_practica": None, "registro_completo": False,
    }
    assert usuarios[ADMIN_DEMO.correo]["perfil"]["es_demo"] is True


@pytest.mark.parametrize(
    ("consulta", "esperados"),
    [
        ("rol=usuario", ["ana.diaz@ejemplo.test", "laura.gomez@ejemplo.test", "anonimo_1@ejemplo.test"]),
        ("rol=admin", ["admin.demo@ejemplo.test", "carlos.perez@ejemplo.test", "marta.ruiz@ejemplo.test",
                       "sin.nombre@ejemplo.test"]),
        ("q=RUIZ", ["marta.ruiz@ejemplo.test"]),  # en el nombre, sin distinguir mayúsculas
        ("q=Ana.DIAZ%40", ["ana.diaz@ejemplo.test"]),  # en el correo
        ("q=%20%20laura%20", ["laura.gomez@ejemplo.test"]),  # sin espacios alrededor
        ("q=demo", ["admin.demo@ejemplo.test"]),
        ("q=ez", ["carlos.perez@ejemplo.test", "laura.gomez@ejemplo.test"]),
        ("q=ez&rol=usuario", ["laura.gomez@ejemplo.test"]),
        ("q=%25", []),  # % es una letra, no un comodín
        ("q=_", ["anonimo_1@ejemplo.test"]),  # _ también
        ("q=nadie", []),
        ("q=", None),  # vacío: sin filtro
    ],
)
def test_filtros_y_conteo_sin_filtrar(cliente, consulta, esperados):
    como(MARTA)
    r = cliente.get(f"/v1/admin/usuarios?{consulta}")
    assert r.status_code == 200, r.text
    validar("lista_usuarios", r.json())
    if esperados is not None:
        assert correos(r) == esperados
    else:
        assert len(correos(r)) == CONTEO["todos"]
    assert r.json()["conteo"] == CONTEO


def test_rol_invalido_422(cliente):
    como(MARTA)
    cuerpo = error(cliente.get("/v1/admin/usuarios?rol=superadmin"), 422, "VALIDACION")
    assert cuerpo["mensaje"] == "Revisa el campo rol."


def test_q_demasiado_largo_422(cliente):
    como(MARTA)
    error(cliente.get("/v1/admin/usuarios", params={"q": "x" * 101}), 422, "VALIDACION")


def test_lista_vacia(cliente, motor):
    como(MARTA)
    with Session(motor) as s:
        for p in s.scalars(select(m.Perfil)):
            s.delete(p)
        s.commit()
    r = cliente.get("/v1/admin/usuarios")
    assert r.json() == {"usuarios": [], "conteo": {"todos": 0, "admin": 0, "usuario": 0}}
    validar("lista_usuarios", r.json())


# PATCH /v1/admin/usuarios/{id} -------------------------------------------------------------


def test_admin_hace_admin_a_un_usuario_y_conserva_su_servidor(cliente, motor):
    como(MARTA)
    r = cliente.patch(f"/v1/admin/usuarios/{LAURA.id}", json={"rol": "admin"})
    assert r.status_code == 200, r.text
    validar("perfil", r.json())
    assert r.json() == {**LAURA.model_dump(mode="json"), "rol": "admin"}
    with Session(motor) as s:
        assert s.get(m.Perfil, LAURA.id).servidor_id == S_LAURA
        assert s.scalar(select(func.count()).select_from(m.Servidor)) == 3
    # Y la lista lo refleja.
    assert cliente.get("/v1/admin/usuarios").json()["conteo"] == {"todos": 7, "admin": 5, "usuario": 2}


@pytest.mark.parametrize(("persona", "alias"), [(CARLOS, "Carlos"), (SIN_NOMBRE_ADMIN, "Servidor")])
def test_admin_pasa_a_usuario_y_se_le_crea_servidor_y_juego(cliente, motor, persona, alias):
    como(MARTA)
    r = cliente.patch(f"/v1/admin/usuarios/{persona.id}", json={"rol": "usuario"})
    assert r.status_code == 200, r.text
    validar("perfil", r.json())
    assert r.json() == {**persona.model_dump(mode="json"), "rol": "usuario"}
    with Session(motor) as s:
        perfil = s.get(m.Perfil, persona.id)
        assert perfil.rol == "usuario"
        assert perfil.servidor_id is not None
        servidor = s.get(m.Servidor, perfil.servidor_id)
        assert (servidor.alias, servidor.entidad_id) == (alias, None)
        juego = s.get(m.Juego, perfil.servidor_id)
        assert (juego.racha, juego.ultima_practica, juego.xp_total, juego.xp_semana) == (0, None, 0, 0)
    usuario = {u["perfil"]["correo"]: u for u in cliente.get("/v1/admin/usuarios").json()["usuarios"]}[persona.correo]
    assert (usuario["racha"], usuario["ultima_practica"]) == (0, None)


def test_volver_a_usuario_no_duplica_el_servidor(cliente, motor):
    """Quien ya tiene servidor (usuario que fue admin) lo recupera con su racha; no se crea otro."""
    como(MARTA)
    assert cliente.patch(f"/v1/admin/usuarios/{LAURA.id}", json={"rol": "admin"}).status_code == 200
    r = cliente.patch(f"/v1/admin/usuarios/{LAURA.id}", json={"rol": "usuario"})
    assert r.status_code == 200, r.text
    assert r.json() == LAURA.model_dump(mode="json")
    with Session(motor) as s:
        assert s.get(m.Perfil, LAURA.id).servidor_id == S_LAURA
        assert s.scalar(select(func.count()).select_from(m.Servidor)) == 3
        assert s.scalar(select(func.count()).select_from(m.Juego)) == 3


def test_mismo_rol_no_cambia_nada(cliente, motor):
    como(MARTA)
    r = cliente.patch(f"/v1/admin/usuarios/{ANA.id}", json={"rol": "usuario"})
    assert r.status_code == 200, r.text
    assert r.json() == ANA.model_dump(mode="json")
    with Session(motor) as s:
        assert s.scalar(select(func.count()).select_from(m.Servidor)) == 3


def test_admin_puede_cambiar_al_admin_demo(cliente):
    """La regla es para quien cambia, no para a quién: un admin real sí puede cambiar una cuenta demo."""
    como(MARTA)
    r = cliente.patch(f"/v1/admin/usuarios/{ADMIN_DEMO.id}", json={"rol": "usuario"})
    assert r.status_code == 200, r.text
    assert r.json()["es_demo"] is True


def test_id_inexistente_404(cliente):
    como(MARTA)
    cuerpo = error(cliente.patch(f"/v1/admin/usuarios/{NO_EXISTE}", json={"rol": "admin"}), 404, "NO_ENCONTRADO")
    assert cuerpo["mensaje"] == "No encontramos a esa persona."


@pytest.mark.parametrize(
    ("ruta", "cuerpo"),
    [
        (f"/v1/admin/usuarios/{LAURA.id}", {"rol": "superadmin"}),
        (f"/v1/admin/usuarios/{LAURA.id}", {}),
        (f"/v1/admin/usuarios/{LAURA.id}", {"rol": "admin", "es_demo": False}),  # additionalProperties: false
        ("/v1/admin/usuarios/no-es-uuid", {"rol": "admin"}),
    ],
)
def test_entrada_invalida_422(cliente, motor, ruta, cuerpo):
    como(MARTA)
    error(cliente.patch(ruta, json=cuerpo), 422, "VALIDACION")
    with Session(motor) as s:
        assert s.get(m.Perfil, LAURA.id).rol == "usuario"


# Acceso a datos ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("nombre", "alias"),
    [("Laura Gómez", "Laura"), ("  Ana  María ", "Ana"), ("", "Servidor"), ("   ", "Servidor"), (None, "Servidor")],
)
def test_alias_como_el_disparador(nombre, alias):
    assert datos.alias_de(nombre) == alias


def test_consultas_en_postgres():
    """Forma del SQL en el dialecto de Supabase: orden con NULLS LAST, búsqueda con lower/LIKE escapado y bloqueo."""
    compilada = datos.consulta_lista("usuario", "50%").compile(dialect=postgresql.dialect())
    lista = str(compilada)
    assert "ORDER BY CASE WHEN (perfiles.rol = " in lista
    assert "lower(perfiles.nombre) ASC NULLS LAST, perfiles.correo" in lista
    assert "perfiles.nombre ILIKE '%%' || %(nombre_1)s::VARCHAR || '%%' ESCAPE '/'" in lista
    assert "perfiles.correo ILIKE '%%' || %(correo_1)s::VARCHAR || '%%' ESCAPE '/'" in lista
    assert compilada.params["nombre_1"] == compilada.params["correo_1"] == "50/%"
    assert "perfiles.rol = %(rol_1)s" in lista
    assert "LEFT OUTER JOIN juego ON juego.servidor_id = perfiles.servidor_id" in lista

    class Capturar:
        def execute(self, consulta):
            self.sql = str(consulta.compile(dialect=postgresql.dialect()))
            return self

        def first(self):
            return None

    capturar = Capturar()
    assert datos.leer_persona_para_cambio(capturar, LAURA.id) is None
    assert capturar.sql.endswith("FOR UPDATE")


# Correos tapados para la cuenta demo (es pública) ---------------------------------------------


def test_admin_demo_ve_tapados_los_correos_reales(cliente):
    como(ADMIN_DEMO)
    r = cliente.get("/v1/admin/usuarios")
    assert r.status_code == 200, r.text
    validar("lista_usuarios", r.json())
    reales = [u["perfil"] for u in r.json()["usuarios"] if not u["perfil"]["es_demo"]]
    assert reales and all(p["nombre"] == datos.NOMBRE_OCULTO for p in reales)
    assert {"la***@ejemplo.test", "ma***@ejemplo.test"} <= {p["correo"] for p in reales}
    por_nombre = {u["perfil"]["nombre"]: u["perfil"]["correo"] for u in r.json()["usuarios"]}
    assert por_nombre["Admin demo"] == "admin.demo@ejemplo.test"  # las cuentas demo se ven completas
    assert not any(c in {"laura.gomez@ejemplo.test", "marta.ruiz@ejemplo.test"} for c in correos(r))


def test_admin_demo_no_ve_nombres_reales(cliente):
    como(ADMIN_DEMO)
    r = cliente.get("/v1/admin/usuarios")
    assert "Laura" not in r.text and "Marta" not in r.text


def test_admin_demo_no_averigua_personas_reales_buscando(cliente):
    como(ADMIN_DEMO)
    assert correos(cliente.get("/v1/admin/usuarios", params={"q": "laura.gomez"})) == []
    assert correos(cliente.get("/v1/admin/usuarios", params={"q": "Laura"})) == []
    assert correos(cliente.get("/v1/admin/usuarios", params={"q": "persona real"})) == []
    assert correos(cliente.get("/v1/admin/usuarios", params={"q": "admin demo"})) == ["admin.demo@ejemplo.test"]


def test_admin_real_ve_los_correos_completos(cliente):
    como(MARTA)
    r = cliente.get("/v1/admin/usuarios", params={"q": "laura.gomez"})
    assert correos(r) == ["laura.gomez@ejemplo.test"]


def test_tapar_correo():
    assert datos.tapar_correo("andrea@correo.co") == "an***@correo.co"
    assert datos.tapar_correo("a@correo.co") == "a***@correo.co"
    assert datos.tapar_correo("sin-arroba") == "***"

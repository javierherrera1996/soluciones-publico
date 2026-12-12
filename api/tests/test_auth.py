"""Ingreso y roles (HAC-7, SPEC §14). Sin red: las llaves se generan aquí y el JWKS no se pide por HTTP."""

import base64
import hashlib
import hmac
import json
import pathlib
import time
from uuid import UUID

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import auth, errores
from app.auth import buscar_perfil, requiere_no_demo, requiere_rol, usuario_actual
from app.config import Config
from app.db.sesion import obtener_sesion
from app.esquemas import Perfil

CONTRATOS = pathlib.Path(__file__).resolve().parents[2] / "contratos"
ESQUEMA_ERROR = Draft202012Validator(json.loads((CONTRATOS / "schemas/error.schema.json").read_text()))
ESQUEMA_PERFIL = Draft202012Validator(json.loads((CONTRATOS / "schemas/perfil.schema.json").read_text()))

LLAVE = ec.generate_private_key(ec.SECP256R1())
OTRA_LLAVE = ec.generate_private_key(ec.SECP256R1())
KID = "llave-de-prueba"
PUBLICA = jwt.algorithms.ECAlgorithm.to_jwk(LLAVE.public_key(), as_dict=True)
JWKS = {"keys": [{**PUBLICA, "kid": KID, "alg": "ES256", "use": "sig"}]}
SECRETO = "secreto-de-prueba-de-al-menos-32-bytes"

USUARIO = Perfil(
    id=UUID("1f0c6c1e-7a52-4c1b-9d8e-2b6a1d3c4e5f"), correo="laura.gomez@ejemplo.test", nombre="Laura Gómez",
    rol="usuario", proveedor="google", es_demo=False, entidad="Secretaría de Movilidad",
)
ADMIN = Perfil(
    id=UUID("6b8e2f4a-1c3d-4e5f-8a9b-0c1d2e3f4a5b"), correo="marta.ruiz@ejemplo.test", nombre="Marta Ruiz",
    rol="admin", proveedor="azure", es_demo=False, entidad=None,
)
ADMIN_DEMO = Perfil(
    id=UUID("0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d"), correo="admin.demo@ejemplo.test", nombre="Admin demo",
    rol="admin", proveedor="email", es_demo=True, entidad=None,
)
PERFILES = {p.id: p for p in (USUARIO, ADMIN, ADMIN_DEMO)}
SIN_PERFIL = UUID("9d9d9d9d-0000-4000-8000-000000000000")

# App de prueba con una ruta de cada tipo.
app = FastAPI()
errores.registrar(app)


@app.get("/yo")
def yo(perfil: Perfil = Depends(usuario_actual)) -> Perfil:
    return perfil


@app.get("/practica")
def practica(perfil: Perfil = Depends(requiere_rol("usuario"))) -> dict:
    return {"rol": perfil.rol}


@app.get("/admin", dependencies=[Depends(requiere_rol("admin"))])
def admin() -> dict:
    return {"ok": True}


@app.patch("/admin/rol", dependencies=[Depends(requiere_rol("admin")), Depends(requiere_no_demo)])
def cambiar_rol() -> dict:
    return {"ok": True}


def claims_de(sub: UUID | str | None = USUARIO.id, **cambios) -> dict:
    """Claims como los de Supabase. `cambios` reemplaza claims; con valor None, los quita."""
    ahora = int(time.time())
    claims = {"sub": sub and str(sub), "aud": "authenticated", "exp": ahora + 600, "iat": ahora}
    claims.update({"role": "authenticated", **cambios})
    return {k: v for k, v in claims.items() if v is not None}


def token(sub: UUID | str | None = USUARIO.id, llave=LLAVE, alg="ES256", kid: str | None = KID, **cambios) -> str:
    return jwt.encode(claims_de(sub, **cambios), llave, algorithm=alg, headers={"kid": kid} if kid else None)


def hs256_a_mano(claims: dict, secreto: bytes, kid: str | None = None) -> str:
    """HS256 armado sin PyJWT, que se niega a firmar con llaves vacías o con forma de llave pública."""

    def b64(datos: bytes) -> bytes:
        return base64.urlsafe_b64encode(datos).rstrip(b"=")

    encabezado = {"alg": "HS256", "typ": "JWT", **({"kid": kid} if kid else {})}
    cuerpo = b64(json.dumps(encabezado).encode()) + b"." + b64(json.dumps(claims).encode())
    return (cuerpo + b"." + b64(hmac.new(secreto, cuerpo, hashlib.sha256).digest())).decode()


def con(t: str) -> dict:
    return {"Authorization": f"Bearer {t}"}


@pytest.fixture
def pedidas_jwks(monkeypatch) -> list[int]:
    """Cliente JWKS real de PyJWT, pero sin red: fetch_data devuelve el JWKS de prueba y cuenta las veces."""
    pedidas: list[int] = []
    cliente = jwt.PyJWKClient("https://ejemplo.test/auth/v1/.well-known/jwks.json", lifespan=600)

    def falso() -> dict:
        pedidas.append(1)
        cliente.jwk_set_cache.put(JWKS)
        return JWKS

    monkeypatch.setattr(cliente, "fetch_data", falso)
    monkeypatch.setattr(auth, "cliente_jwks", lambda: cliente)
    return pedidas


@pytest.fixture
def cliente(monkeypatch, pedidas_jwks) -> TestClient:
    monkeypatch.setattr(auth, "config", lambda: Config(_env_file=None, supabase_jwt_secret=""))
    app.dependency_overrides[buscar_perfil] = lambda: PERFILES.get
    yield TestClient(app)
    app.dependency_overrides.clear()


def error(r, estado: int, codigo: str) -> dict:
    assert r.status_code == estado, r.text
    cuerpo = r.json()
    ESQUEMA_ERROR.validate(cuerpo)
    assert cuerpo["error"]["codigo"] == codigo
    return cuerpo["error"]


# 401: token ausente o inválido --------------------------------------------------------------


def test_sin_encabezado_401(cliente):
    error(cliente.get("/yo"), 401, "NO_AUTENTICADO")


@pytest.mark.parametrize(
    "valor",
    [
        "Bearer",
        "Bearer ",
        "Basic dXN1YXJpbzpjbGF2ZQ==",
        "Token abc",
        "Bearer no-es-un-jwt",
        "Bearer a.b.c",
        "sin-esquema",
    ],
)
def test_bearer_mal_formado_401(cliente, valor):
    error(cliente.get("/yo", headers={"Authorization": valor}), 401, "NO_AUTENTICADO")


def test_bearer_en_minusculas_sirve(cliente):
    assert cliente.get("/yo", headers={"Authorization": f"bearer {token()}"}).status_code == 200


def test_firma_con_otra_llave_401(cliente):
    error(cliente.get("/yo", headers=con(token(llave=OTRA_LLAVE))), 401, "NO_AUTENTICADO")


def test_kid_desconocido_401(cliente):
    error(cliente.get("/yo", headers=con(token(llave=OTRA_LLAVE, kid="otra-llave"))), 401, "NO_AUTENTICADO")


def test_vencido_401(cliente):
    hace_una_hora = int(time.time()) - 3600
    error(cliente.get("/yo", headers=con(token(exp=hace_una_hora, iat=hace_una_hora - 600))), 401, "NO_AUTENTICADO")


def test_aud_incorrecto_401(cliente):
    error(cliente.get("/yo", headers=con(token(aud="anon"))), 401, "NO_AUTENTICADO")


@pytest.mark.parametrize("falta", ["exp", "sub", "aud"])
def test_sin_claim_obligatorio_401(cliente, falta):
    error(cliente.get("/yo", headers=con(token(**{falta: None}))), 401, "NO_AUTENTICADO")


def test_sub_que_no_es_uuid_401(cliente):
    error(cliente.get("/yo", headers=con(token(sub="no-es-uuid"))), 401, "NO_AUTENTICADO")


def test_hs256_sin_secreto_401(cliente):
    error(cliente.get("/yo", headers=con(token(llave=SECRETO, alg="HS256", kid=None))), 401, "NO_AUTENTICADO")


def test_hs256_con_secreto_200(cliente, monkeypatch):
    monkeypatch.setattr(auth, "config", lambda: Config(_env_file=None, supabase_jwt_secret=SECRETO))
    r = cliente.get("/yo", headers=con(token(llave=SECRETO, alg="HS256", kid=None)))
    assert r.status_code == 200
    assert r.json()["id"] == str(USUARIO.id)


def test_hs256_con_otro_secreto_401(cliente, monkeypatch):
    monkeypatch.setattr(auth, "config", lambda: Config(_env_file=None, supabase_jwt_secret=SECRETO))
    t = token(llave="otro-secreto-de-prueba-de-32-bytes-o-mas", alg="HS256", kid=None)
    error(cliente.get("/yo", headers=con(t)), 401, "NO_AUTENTICADO")


def test_alg_none_401(cliente, monkeypatch):
    monkeypatch.setattr(auth, "config", lambda: Config(_env_file=None, supabase_jwt_secret=SECRETO))
    error(cliente.get("/yo", headers=con(token(llave=None, alg="none", kid=None))), 401, "NO_AUTENTICADO")


def test_hs256_firmado_con_la_llave_publica_401(cliente):
    """Confusión de algoritmos: un HS256 firmado con la llave pública (que cualquiera ve en el JWKS) no pasa."""
    pem = LLAVE.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
    falso = hs256_a_mano(claims_de(ADMIN.id), pem, kid=KID)
    error(cliente.get("/admin", headers=con(falso)), 401, "NO_AUTENTICADO")


def test_hs256_con_secreto_vacio_401(cliente):
    """Sin SUPABASE_JWT_SECRET no hay secreto vacío que valga."""
    error(cliente.get("/admin", headers=con(hs256_a_mano(claims_de(ADMIN.id), b""))), 401, "NO_AUTENTICADO")


def test_sin_token_no_abre_la_base(monkeypatch, pedidas_jwks):
    """El token se verifica antes de pedir la sesión de base."""

    def sesion_prohibida():
        raise AssertionError("No debía abrir la sesión de base sin un token válido.")
        yield

    app.dependency_overrides[obtener_sesion] = sesion_prohibida
    try:
        error(TestClient(app).get("/admin"), 401, "NO_AUTENTICADO")
        error(TestClient(app).get("/admin", headers=con(token(llave=OTRA_LLAVE))), 401, "NO_AUTENTICADO")
    finally:
        app.dependency_overrides.clear()


def test_sub_sin_perfil_401(cliente):
    cuerpo = error(cliente.get("/yo", headers=con(token(sub=SIN_PERFIL))), 401, "NO_AUTENTICADO")
    assert cuerpo["mensaje"] == "Tu cuenta todavía no tiene perfil. Vuelve a entrar."


# 200 y 403: el rol sale de perfiles --------------------------------------------------------------


def test_usuario_en_ruta_de_usuario_200(cliente):
    r = cliente.get("/practica", headers=con(token(sub=USUARIO.id)))
    assert r.status_code == 200
    assert r.json() == {"rol": "usuario"}


def test_usuario_actual_devuelve_el_perfil(cliente):
    r = cliente.get("/yo", headers=con(token(sub=USUARIO.id)))
    assert r.status_code == 200
    ESQUEMA_PERFIL.validate(r.json())
    assert r.json() == USUARIO.model_dump(mode="json")


def test_usuario_en_ruta_de_admin_403(cliente):
    error(cliente.get("/admin", headers=con(token(sub=USUARIO.id))), 403, "SIN_PERMISO")


def test_rol_del_token_no_cuenta(cliente):
    """Un usuario que se pone `rol: admin` en el token sigue siendo usuario."""
    t = token(sub=USUARIO.id, user_metadata={"rol": "admin"}, app_metadata={"rol": "admin"}, rol="admin")
    error(cliente.get("/admin", headers=con(t)), 403, "SIN_PERMISO")


def test_admin_en_ruta_de_admin_200(cliente):
    r = cliente.get("/admin", headers=con(token(sub=ADMIN.id)))
    assert r.status_code == 200
    assert r.json() == {"ok": True}


def test_admin_en_ruta_de_usuario_403(cliente):
    error(cliente.get("/practica", headers=con(token(sub=ADMIN.id))), 403, "SIN_PERMISO")


def test_admin_en_ruta_no_demo_200(cliente):
    assert cliente.patch("/admin/rol", headers=con(token(sub=ADMIN.id))).status_code == 200


def test_admin_demo_en_ruta_no_demo_403(cliente):
    error(cliente.patch("/admin/rol", headers=con(token(sub=ADMIN_DEMO.id))), 403, "SIN_PERMISO")


def test_admin_demo_puede_mirar_200(cliente):
    assert cliente.get("/admin", headers=con(token(sub=ADMIN_DEMO.id))).status_code == 200


def test_jwks_se_pide_una_vez(cliente, pedidas_jwks):
    for sub in (USUARIO.id, ADMIN.id, ADMIN_DEMO.id):
        assert cliente.get("/yo", headers=con(token(sub=sub))).status_code == 200
    assert len(pedidas_jwks) == 1


def test_un_cliente_jwks_por_proceso(monkeypatch):
    monkeypatch.setattr(auth, "config", lambda: Config(_env_file=None, supabase_url="https://abc.supabase.co/"))
    auth.cliente_jwks.cache_clear()
    try:
        assert auth.cliente_jwks() is auth.cliente_jwks()
        assert auth.cliente_jwks().uri == "https://abc.supabase.co/auth/v1/.well-known/jwks.json"
    finally:
        auth.cliente_jwks.cache_clear()


def test_sin_supabase_url_401(monkeypatch):
    """Sin SUPABASE_URL no hay de dónde sacar las llaves: el token no pasa (y no se intenta ninguna conexión)."""
    monkeypatch.setattr(auth, "config", lambda: Config(_env_file=None, supabase_url=""))
    auth.cliente_jwks.cache_clear()
    try:
        with pytest.raises(errores.ErrorApi) as e:
            auth.verificar_token(token())
        assert e.value.codigo == "NO_AUTENTICADO"
    finally:
        auth.cliente_jwks.cache_clear()


# Perfil y la consulta a la base --------------------------------------------------------------


@pytest.mark.parametrize("nombre", ["perfil.json", "perfil.admin.json", "perfil.demo.json"])
def test_perfil_sigue_el_contrato(nombre):
    ejemplo = json.loads((CONTRATOS / "ejemplos" / nombre).read_text())
    perfil = Perfil.model_validate(ejemplo)
    assert perfil.model_dump(mode="json") == ejemplo
    ESQUEMA_PERFIL.validate(perfil.model_dump(mode="json"))


def test_buscar_perfil_lee_perfiles_con_su_entidad():
    """La consulta de verdad, sobre SQLite con las columnas del SPEC §4 que usa."""
    motor = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    with motor.begin() as c:
        c.execute(text("create table entidades (id text primary key, nombre text not null)"))
        c.execute(text("create table servidores (id text primary key, entidad_id text references entidades(id))"))
        c.execute(text(
            "create table perfiles (id text primary key, correo text not null, nombre text, rol text not null,"
            " proveedor text, es_demo boolean not null, servidor_id text references servidores(id))"
        ))
        c.execute(text("insert into entidades values ('e1', 'Secretaría de Movilidad')"))
        c.execute(text("insert into servidores values ('s1', 'e1')"))
        insertar = text("insert into perfiles values (:id, :correo, :nombre, :rol, :proveedor, :es_demo, :servidor_id)")
        c.execute(insertar, {**USUARIO.model_dump(exclude={"entidad"}), "id": str(USUARIO.id), "servidor_id": "s1"})
        c.execute(insertar, {**ADMIN.model_dump(exclude={"entidad"}), "id": str(ADMIN.id), "servidor_id": None})

    with Session(motor) as sesion:
        buscar = buscar_perfil(sesion)
        assert buscar(USUARIO.id) == USUARIO
        assert buscar(ADMIN.id) == ADMIN
        assert buscar(SIN_PERFIL) is None

"""Rutas de notificaciones (HAC-26): campana, preferencias, llave VAPID, suscripciones y el despacho del cron.

Sin base: `usuario_actual`, el repositorio, el push y el reloj se reemplazan con `app.dependency_overrides`.
Cada salida se valida contra su schema de `contratos/`. Las consultas SQL reales se prueban en
`test_notificaciones_integracion.py` (con un Postgres local) y aquí solo se compilan.
"""

import base64
import json
import uuid
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from sqlalchemy.dialects import postgresql

from app.auth import usuario_actual
from app.config import config
from app.esquemas import Perfil
from app.main import app
from app.notificaciones import push as modulo_push
from app.notificaciones.despacho import Candidato, Momento, NuevoAviso, momento_en_bogota
from app.notificaciones.esquemas import PreferenciasNotificacion, SuscripcionPush
from app.notificaciones.push import SuscripcionGuardada, enviador_push
from app.notificaciones.repositorio import (
    MAX_SUSCRIPCIONES,
    FilaNotificacion,
    RepositorioNotificaciones,
    consulta_candidatos,
    repositorio_notificaciones,
)
from app.routers.notificaciones import LIMITE_LISTA, MENSAJE_SERVICIO_NO_PERMITIDO, instante_actual

RAIZ = Path(__file__).resolve().parents[2]
SCHEMAS = RAIZ / "contratos" / "schemas"
EJEMPLOS = RAIZ / "contratos" / "ejemplos"


def _validadores() -> dict[str, Draft202012Validator]:
    schemas = {r.name.removesuffix(".schema.json"): json.loads(r.read_text()) for r in SCHEMAS.glob("*.schema.json")}
    registro = Registry().with_resources((s["$id"], Resource.from_contents(s)) for s in schemas.values())
    return {
        nombre: Draft202012Validator(s, registry=registro, format_checker=Draft202012Validator.FORMAT_CHECKER)
        for nombre, s in schemas.items()
    }


VALIDADORES = _validadores()


def ejemplo(nombre: str) -> Any:
    return json.loads((EJEMPLOS / f"{nombre}.json").read_text(encoding="utf-8"))


def cumple(nombre: str, cuerpo: Any) -> Any:
    fallas = [f"{'/'.join(map(str, f.path))}: {f.message}" for f in VALIDADORES[nombre].iter_errors(cuerpo)]
    assert not fallas, f"{nombre}: {fallas}"
    return cuerpo


def ok(r, schema: str) -> Any:
    assert r.status_code == 200, r.text
    return cumple(schema, r.json())


def error(r, estado: int, codigo: str) -> dict:
    assert r.status_code == estado, r.text
    assert cumple("error", r.json())["error"]["codigo"] == codigo
    return r.json()["error"]


def b64url(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).decode().rstrip("=")


def llaves_p256() -> tuple[ec.EllipticCurvePrivateKey, str, str]:
    """Un par P-256 nuevo: (llave, privada cruda en base64url, pública sin comprimir en base64url)."""
    llave = ec.generate_private_key(ec.SECP256R1())
    privada = b64url(llave.private_numbers().private_value.to_bytes(32, "big"))
    publica = b64url(llave.public_key().public_bytes(serialization.Encoding.X962,
                                                     serialization.PublicFormat.UncompressedPoint))
    return llave, privada, publica


# Personas y datos ficticios ------------------------------------------------------------------

USUARIO = Perfil(
    id=UUID("1f0c6c1e-7a52-4c1b-9d8e-2b6a1d3c4e5f"), correo="laura.gomez@ejemplo.test", nombre="Laura Gómez",
    rol="usuario", proveedor="google", es_demo=False, entidad="Secretaría de Movilidad",
)
OTRO = Perfil(
    id=UUID("2a1b3c4d-5e6f-4a7b-8c9d-0e1f2a3b4c5d"), correo="pedro.ruiz@ejemplo.test", nombre="Pedro Ruiz",
    rol="usuario", proveedor="azure", es_demo=False, entidad=None,
)
ADMIN = Perfil(
    id=UUID("6b8e2f4a-1c3d-4e5f-8a9b-0c1d2e3f4a5b"), correo="marta.ruiz@ejemplo.test", nombre="Marta Ruiz",
    rol="admin", proveedor="azure", es_demo=False, entidad=None,
)
ADMIN_DEMO = Perfil(
    id=UUID("0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d"), correo="admin.demo@ejemplo.test", nombre=None,
    rol="admin", proveedor="email", es_demo=True, entidad=None,
)

# 12-dic-2026, 7:00 p. m. de Bogotá (UTC-5).
AHORA = datetime(2026, 12, 13, 0, 0, tzinfo=UTC)
# El ejemplo del contrato usa push.ejemplo.test, que la API ya no acepta: solo servicios push conocidos (SSRF).
FCM = "https://fcm.googleapis.com/fcm/send/"
SUSCRIPCION = ejemplo("suscripcion_push") | {"endpoint": FCM + "suscripciones/abc123-ejemplo"}
SECRETO = "secreto-de-prueba-del-cron"


@dataclass
class SuscripcionFalsa:
    perfil_id: UUID
    endpoint: str
    p256dh: str
    auth: str
    user_agent: str | None
    orden: int


@dataclass
class RepositorioFalso:
    """Los mismos métodos de RepositorioNotificaciones, en memoria."""

    notificaciones: dict[UUID, tuple[UUID, FilaNotificacion]] = field(default_factory=dict)  # id -> (dueño, fila)
    preferencias_guardadas: dict[UUID, PreferenciasNotificacion] = field(default_factory=dict)
    suscripciones: dict[str, SuscripcionFalsa] = field(default_factory=dict)
    candidatos_: list[Candidato] = field(default_factory=list)
    libre: bool = True
    confirmaciones: int = 0
    _orden: int = 0

    def agregar(self, perfil_id: UUID, creada: datetime, leida: bool = False, **cambios) -> FilaNotificacion:
        datos = {"id": uuid.uuid4(), "tipo": "sistema", "titulo": "Bienvenida", "cuerpo": "Practica cinco minutos.",
                 "url": "/inicio", "creada": creada, "leida_en": creada if leida else None} | cambios
        fila = FilaNotificacion(**datos)
        self.notificaciones[fila.id] = (perfil_id, fila)
        return fila

    def listar(self, perfil_id: UUID, limite: int) -> list[FilaNotificacion]:
        propias = [f for dueno, f in self.notificaciones.values() if dueno == perfil_id]
        return sorted(propias, key=lambda f: (f.creada, f.id), reverse=True)[:limite]

    def contar_sin_leer(self, perfil_id: UUID) -> int:
        return sum(1 for dueno, f in self.notificaciones.values() if dueno == perfil_id and f.leida_en is None)

    def marcar_leida(self, perfil_id: UUID, notificacion_id: UUID, ahora: datetime) -> FilaNotificacion | None:
        dueno, fila = self.notificaciones.get(notificacion_id, (None, None))
        if dueno != perfil_id or fila is None:
            return None
        fila = replace(fila, leida_en=fila.leida_en or ahora)
        self.notificaciones[notificacion_id] = (dueno, fila)
        return fila

    def preferencias(self, perfil_id: UUID) -> PreferenciasNotificacion | None:
        return self.preferencias_guardadas.get(perfil_id)

    def guardar_preferencias(self, perfil_id: UUID, p: PreferenciasNotificacion, ahora: datetime) -> None:
        self.preferencias_guardadas[perfil_id] = p

    def guardar_suscripcion(self, perfil_id: UUID, s: SuscripcionPush, user_agent: str | None) -> None:
        self._orden += 1
        self.suscripciones[s.endpoint] = SuscripcionFalsa(perfil_id, s.endpoint, s.keys.p256dh, s.keys.auth,
                                                          user_agent, self._orden)
        propias = sorted((x for x in self.suscripciones.values() if x.perfil_id == perfil_id), key=lambda x: -x.orden)
        for vieja in propias[MAX_SUSCRIPCIONES:]:
            del self.suscripciones[vieja.endpoint]

    def borrar_suscripcion(self, perfil_id: UUID, endpoint: str) -> None:
        if endpoint in self.suscripciones and self.suscripciones[endpoint].perfil_id == perfil_id:
            del self.suscripciones[endpoint]

    def bloquear_despacho(self) -> bool:
        return self.libre

    def candidatos(self, momento: Momento) -> list[Candidato]:
        # Como la consulta real: marca lo que ya recibió hoy.
        def ya(perfil_id: UUID, tipo: str) -> bool:
            return any(d == perfil_id and f.tipo == tipo and f.creada >= momento.inicio_del_dia
                       for d, f in self.notificaciones.values())

        return [replace(c, recordatorio_hoy=ya(c.perfil_id, "recordatorio"),
                        racha_hoy=ya(c.perfil_id, "racha_en_riesgo")) for c in self.candidatos_]

    def crear_avisos(self, avisos, creada: datetime) -> None:
        for a in avisos:
            self.agregar(a.perfil_id, creada, id=a.id, tipo=a.tipo, titulo=a.titulo, cuerpo=a.cuerpo, url=a.url)

    def suscripciones_de(self, perfil_ids) -> list[SuscripcionGuardada]:
        return [SuscripcionGuardada(s.perfil_id, s.endpoint, s.p256dh, s.auth)
                for s in sorted(self.suscripciones.values(), key=lambda x: x.orden) if s.perfil_id in perfil_ids]

    def borrar_suscripciones(self, endpoints) -> int:
        borradas = [e for e in endpoints if self.suscripciones.pop(e, None)]
        return len(borradas)

    def confirmar(self) -> None:
        self.confirmaciones += 1


@dataclass
class EnviadorFalso:
    """Responde según el endpoint: los que terminan en «-410» o «-404» están vencidos y los «-500» fallan."""

    enviados: list[tuple[str, dict]] = field(default_factory=list)

    def enviar(self, suscripcion: SuscripcionGuardada, datos: dict) -> str:
        self.enviados.append((suscripcion.endpoint, datos))
        if suscripcion.endpoint.endswith(("-410", "-404")):
            return "vencida"
        return "fallido" if suscripcion.endpoint.endswith("-500") else "enviado"


@dataclass
class Contexto:
    perfil: Perfil = field(default_factory=lambda: USUARIO)
    ahora: datetime = AHORA
    enviador: EnviadorFalso | None = field(default_factory=EnviadorFalso)


@pytest.fixture
def repo() -> RepositorioFalso:
    return RepositorioFalso()


@pytest.fixture
def ctx() -> Contexto:
    return Contexto()


@pytest.fixture
def entorno(monkeypatch):
    """Cambia variables de entorno de la API (config() está en caché) y deja todo como estaba al final."""
    for nombre in ("VAPID_CLAVE_PUBLICA", "VAPID_CLAVE_PRIVADA", "VAPID_CORREO", "CRON_SECRETO"):
        monkeypatch.setenv(nombre, "")

    def poner(**variables: str) -> None:
        for nombre, valor in variables.items():
            monkeypatch.setenv(nombre, valor)
        config.cache_clear()

    config.cache_clear()
    yield poner
    config.cache_clear()


@pytest.fixture
def cliente(repo, ctx, entorno) -> TestClient:
    app.dependency_overrides[usuario_actual] = lambda: ctx.perfil
    app.dependency_overrides[repositorio_notificaciones] = lambda: repo
    app.dependency_overrides[instante_actual] = lambda: ctx.ahora
    app.dependency_overrides[enviador_push] = lambda: ctx.enviador
    yield TestClient(app)
    app.dependency_overrides.clear()


RUTAS = [
    ("get", "/v1/notificaciones", None),
    ("post", f"/v1/notificaciones/{uuid.uuid4()}/leida", None),
    ("get", "/v1/notificaciones/preferencias", None),
    ("put", "/v1/notificaciones/preferencias", ejemplo("preferencias_notificacion")),
    ("get", "/v1/notificaciones/clave", None),
    ("post", "/v1/notificaciones/suscripcion", SUSCRIPCION),
    ("delete", "/v1/notificaciones/suscripcion", SUSCRIPCION),
]


# Permisos -------------------------------------------------------------------------------------


@pytest.mark.parametrize(("metodo", "ruta", "cuerpo"), RUTAS)
def test_sin_token_401(metodo, ruta, cuerpo, repo):
    app.dependency_overrides[repositorio_notificaciones] = lambda: repo
    try:
        r = TestClient(app).request(metodo, ruta, json=cuerpo)
    finally:
        app.dependency_overrides.clear()
    error(r, 401, "NO_AUTENTICADO")
    assert repo.confirmaciones == 0


def test_sin_token_y_cuerpo_invalido_401(repo):
    """El token se revisa antes que la entrada."""
    app.dependency_overrides[repositorio_notificaciones] = lambda: repo
    try:
        r = TestClient(app).put("/v1/notificaciones/preferencias", json={"nada": 1})
    finally:
        app.dependency_overrides.clear()
    error(r, 401, "NO_AUTENTICADO")


@pytest.mark.parametrize("perfil", [USUARIO, ADMIN, ADMIN_DEMO], ids=["usuario", "admin", "admin_demo"])
def test_los_dos_roles_y_la_demo_usan_sus_avisos(cliente, ctx, repo, perfil):
    ctx.perfil = perfil
    repo.agregar(perfil.id, AHORA)
    assert ok(cliente.get("/v1/notificaciones"), "lista_notificaciones")["sin_leer"] == 1
    assert ok(cliente.put("/v1/notificaciones/preferencias", json=ejemplo("preferencias_notificacion")),
              "preferencias_notificacion")
    assert cliente.post("/v1/notificaciones/suscripcion", json=SUSCRIPCION).status_code == 204


# GET /v1/notificaciones ------------------------------------------------------------------------


def test_lista_vacia(cliente):
    assert ok(cliente.get("/v1/notificaciones"), "lista_notificaciones") == {"notificaciones": [], "sin_leer": 0}


def test_lista_las_propias_mas_recientes_primero(cliente, repo):
    vieja = repo.agregar(USUARIO.id, AHORA - timedelta(days=1), leida=True, url=None)
    nueva = repo.agregar(USUARIO.id, AHORA, tipo="racha_en_riesgo", titulo="¡Tu racha de 12 días está en riesgo!")
    repo.agregar(OTRO.id, AHORA + timedelta(hours=1))  # de otra persona: no sale
    cuerpo = ok(cliente.get("/v1/notificaciones"), "lista_notificaciones")
    assert [n["id"] for n in cuerpo["notificaciones"]] == [str(nueva.id), str(vieja.id)]
    assert cuerpo["sin_leer"] == 1
    primera = cuerpo["notificaciones"][0]
    assert primera["leida"] is False and primera["tipo"] == "racha_en_riesgo" and primera["url"] == "/inicio"
    assert datetime.fromisoformat(primera["creada"]) == AHORA
    assert cuerpo["notificaciones"][1]["leida"] is True and cuerpo["notificaciones"][1]["url"] is None


def test_lista_corta_pero_cuenta_todas_las_sin_leer(cliente, repo):
    for i in range(LIMITE_LISTA + 5):
        repo.agregar(USUARIO.id, AHORA - timedelta(minutes=i))
    cuerpo = ok(cliente.get("/v1/notificaciones"), "lista_notificaciones")
    assert len(cuerpo["notificaciones"]) == LIMITE_LISTA
    assert cuerpo["sin_leer"] == LIMITE_LISTA + 5


def test_el_ejemplo_del_contrato_cabe_en_el_modelo():
    from app.notificaciones.esquemas import ListaNotificaciones

    lista = ejemplo("lista_notificaciones")
    assert cumple("lista_notificaciones", ListaNotificaciones.model_validate(lista).model_dump(mode="json"))


# POST /v1/notificaciones/{id}/leida -----------------------------------------------------------


def test_marcar_leida(cliente, repo, ctx):
    fila = repo.agregar(USUARIO.id, AHORA - timedelta(hours=2))
    cuerpo = ok(cliente.post(f"/v1/notificaciones/{fila.id}/leida"), "notificacion")
    assert cuerpo["id"] == str(fila.id) and cuerpo["leida"] is True
    assert repo.notificaciones[fila.id][1].leida_en == AHORA and repo.confirmaciones == 1
    # Repetir no cambia la fecha de la primera lectura.
    ctx.ahora = AHORA + timedelta(hours=1)
    assert ok(cliente.post(f"/v1/notificaciones/{fila.id}/leida"), "notificacion")["leida"] is True
    assert repo.notificaciones[fila.id][1].leida_en == AHORA
    assert ok(cliente.get("/v1/notificaciones"), "lista_notificaciones")["sin_leer"] == 0


def test_marcar_leida_ajena_o_inexistente_404(cliente, repo):
    ajena = repo.agregar(OTRO.id, AHORA)
    for id_ in (ajena.id, uuid.uuid4()):
        error(cliente.post(f"/v1/notificaciones/{id_}/leida"), 404, "NO_ENCONTRADO")
    assert repo.notificaciones[ajena.id][1].leida_en is None and repo.confirmaciones == 0


def test_marcar_leida_id_invalido_422(cliente):
    error(cliente.post("/v1/notificaciones/no-es-uuid/leida"), 422, "VALIDACION")


# Preferencias ---------------------------------------------------------------------------------


def test_preferencias_por_defecto(cliente):
    assert ok(cliente.get("/v1/notificaciones/preferencias"), "preferencias_notificacion") == {
        "recordatorio_activo": True, "hora_recordatorio": None, "push_activo": False,
    }


@pytest.mark.parametrize("cuerpo", [
    {"recordatorio_activo": True, "hora_recordatorio": 7, "push_activo": False},
    {"recordatorio_activo": False, "hora_recordatorio": None, "push_activo": True},
    {"recordatorio_activo": True, "hora_recordatorio": 0, "push_activo": True},
    {"recordatorio_activo": True, "hora_recordatorio": 23, "push_activo": False},
])
def test_guardar_preferencias(cliente, repo, cuerpo):
    assert ok(cliente.put("/v1/notificaciones/preferencias", json=cuerpo), "preferencias_notificacion") == cuerpo
    assert ok(cliente.get("/v1/notificaciones/preferencias"), "preferencias_notificacion") == cuerpo
    assert repo.confirmaciones == 1


@pytest.mark.parametrize("cuerpo", [
    {},
    {"recordatorio_activo": True, "push_activo": False},  # falta la hora (puede ser null, pero va)
    {"recordatorio_activo": True, "hora_recordatorio": 24, "push_activo": False},
    {"recordatorio_activo": True, "hora_recordatorio": -1, "push_activo": False},
    {"recordatorio_activo": True, "hora_recordatorio": "7", "push_activo": False},
    {"recordatorio_activo": True, "hora_recordatorio": 7.5, "push_activo": False},
    {"recordatorio_activo": "true", "hora_recordatorio": 7, "push_activo": False},
    {"recordatorio_activo": True, "hora_recordatorio": 7, "push_activo": 1},
    {"recordatorio_activo": True, "hora_recordatorio": 7, "push_activo": False, "perfil_id": str(OTRO.id)},
])
def test_preferencias_invalidas_422(cliente, repo, cuerpo):
    error(cliente.put("/v1/notificaciones/preferencias", json=cuerpo), 422, "VALIDACION")
    assert repo.preferencias_guardadas == {}
    # El schema del contrato también las rechaza.
    assert list(VALIDADORES["preferencias_notificacion"].iter_errors(cuerpo))


def test_preferencias_son_de_cada_persona(cliente, ctx):
    cliente.put("/v1/notificaciones/preferencias", json={"recordatorio_activo": False, "hora_recordatorio": 9,
                                                          "push_activo": True})
    ctx.perfil = OTRO
    assert ok(cliente.get("/v1/notificaciones/preferencias"), "preferencias_notificacion")["hora_recordatorio"] is None


# GET /v1/notificaciones/clave -----------------------------------------------------------------


def test_clave_sin_llaves_vapid_no_disponible(cliente):
    cuerpo = error(cliente.get("/v1/notificaciones/clave"), 503, "NO_DISPONIBLE")
    assert cuerpo["reintentable"] is True


@pytest.mark.parametrize("faltante", ["VAPID_CLAVE_PUBLICA", "VAPID_CLAVE_PRIVADA", "VAPID_CORREO"])
def test_clave_con_una_variable_vacia_no_disponible(cliente, entorno, faltante):
    _, privada, publica = llaves_p256()
    entorno(VAPID_CLAVE_PUBLICA=publica, VAPID_CLAVE_PRIVADA=privada, VAPID_CORREO="mailto:soporte@ejemplo.test")
    entorno(**{faltante: ""})
    error(cliente.get("/v1/notificaciones/clave"), 503, "NO_DISPONIBLE")


def test_clave_publica(cliente, entorno):
    _, privada, publica = llaves_p256()
    entorno(VAPID_CLAVE_PUBLICA=f" {publica}= ", VAPID_CLAVE_PRIVADA=privada, VAPID_CORREO="soporte@ejemplo.test")
    assert ok(cliente.get("/v1/notificaciones/clave"), "clave_push") == {"clave_publica": publica}


@pytest.mark.parametrize("mala", ["no-es-una-llave", "BClave-publica-VAPID-de-ejemplo_no-es-real", "AAAA+/=="])
def test_clave_publica_mal_formada_no_disponible(cliente, entorno, mala):
    _, privada, _ = llaves_p256()
    entorno(VAPID_CLAVE_PUBLICA=mala, VAPID_CLAVE_PRIVADA=privada, VAPID_CORREO="mailto:soporte@ejemplo.test")
    error(cliente.get("/v1/notificaciones/clave"), 503, "NO_DISPONIBLE")


# Suscripciones --------------------------------------------------------------------------------


def suscripcion(n: int | str = "abc", **llaves) -> dict:
    return SUSCRIPCION | {"endpoint": f"https://fcm.googleapis.com/fcm/send/suscripciones/{n}"} | (
        {"keys": SUSCRIPCION["keys"] | llaves} if llaves else {})


def test_suscribir_y_desuscribir(cliente, repo):
    r = cliente.post("/v1/notificaciones/suscripcion", json=SUSCRIPCION, headers={"User-Agent": "Navegador/1.0"})
    assert r.status_code == 204 and r.content == b""
    guardada = repo.suscripciones[SUSCRIPCION["endpoint"]]
    assert (guardada.perfil_id, guardada.p256dh, guardada.auth, guardada.user_agent) == (
        USUARIO.id, SUSCRIPCION["keys"]["p256dh"], SUSCRIPCION["keys"]["auth"], "Navegador/1.0")
    r = cliente.request("DELETE", "/v1/notificaciones/suscripcion", json=SUSCRIPCION)
    assert r.status_code == 204 and r.content == b"" and repo.suscripciones == {}
    # Otra vez: ya no está, igual 204.
    assert cliente.request("DELETE", "/v1/notificaciones/suscripcion", json=SUSCRIPCION).status_code == 204


def test_suscribir_de_nuevo_actualiza_las_llaves(cliente, repo):
    cliente.post("/v1/notificaciones/suscripcion", json=SUSCRIPCION)
    cliente.post("/v1/notificaciones/suscripcion", json=suscripcion("abc123-ejemplo", auth="otra-auth"))
    assert len(repo.suscripciones) == 1
    assert repo.suscripciones[SUSCRIPCION["endpoint"]].auth == "otra-auth"


def test_el_navegador_pasa_a_quien_entro_despues(cliente, repo, ctx):
    cliente.post("/v1/notificaciones/suscripcion", json=SUSCRIPCION)
    ctx.perfil = OTRO
    cliente.post("/v1/notificaciones/suscripcion", json=SUSCRIPCION)
    assert repo.suscripciones[SUSCRIPCION["endpoint"]].perfil_id == OTRO.id


def test_no_se_borra_la_suscripcion_de_otra_persona(cliente, repo, ctx):
    cliente.post("/v1/notificaciones/suscripcion", json=SUSCRIPCION)
    ctx.perfil = OTRO
    assert cliente.request("DELETE", "/v1/notificaciones/suscripcion", json=SUSCRIPCION).status_code == 204
    assert repo.suscripciones[SUSCRIPCION["endpoint"]].perfil_id == USUARIO.id


@pytest.mark.parametrize("cuerpo", [
    {},
    {"endpoint": SUSCRIPCION["endpoint"]},
    SUSCRIPCION | {"endpoint": "http://push.ejemplo.test/x"},
    SUSCRIPCION | {"endpoint": "https://fcm.googleapis.com/fcm/send/" + "a" * 2000},
    SUSCRIPCION | {"keys": {"p256dh": "BClave"}},
    SUSCRIPCION | {"keys": {"p256dh": "con espacio", "auth": "auth"}},
    SUSCRIPCION | {"keys": {"p256dh": "B+/clave", "auth": "auth"}},
    SUSCRIPCION | {"keys": SUSCRIPCION["keys"] | {"otra": "x"}},
    SUSCRIPCION | {"perfil_id": str(OTRO.id)},
])
@pytest.mark.parametrize("metodo", ["post", "delete"])
def test_suscripcion_invalida_422(cliente, repo, cuerpo, metodo):
    error(cliente.request(metodo, "/v1/notificaciones/suscripcion", json=cuerpo), 422, "VALIDACION")
    assert repo.suscripciones == {} and repo.confirmaciones == 0
    assert list(VALIDADORES["suscripcion_push"].iter_errors(cuerpo))


def test_endpoint_con_espacios_422(cliente, repo):
    """`format: uri` no deja espacios; el validador de las pruebas no revisa ese formato, la API sí."""
    cuerpo = SUSCRIPCION | {"endpoint": "https://fcm.googleapis.com/fcm/send/con espacio"}
    error(cliente.post("/v1/notificaciones/suscripcion", json=cuerpo), 422, "VALIDACION")
    assert repo.suscripciones == {}


# Solo servicios push conocidos (SSRF): el despacho le hace POST al endpoint desde nuestra red.
PERMITIDOS = [
    "https://fcm.googleapis.com/fcm/send/abc",
    "https://android.googleapis.com/gcm/send/abc",
    "https://updates.push.services.mozilla.com/wpush/v2/abc",
    "https://updates-autopush.push.services.mozilla.com/wpush/v2/abc",
    "https://wns2-par02p.notify.windows.com/w/?token=abc",
    "https://web.push.apple.com/QGx-abc",
    "https://FCM.GoogleAPIs.com/fcm/send/abc",
]
# Los cuatro casos pedidos: host interno, IP, puerto y un subdominio que intenta colarse.
COLADOS = {
    "host interno": "https://metadata.google.internal/computeMetadata/v1/",
    "IP": "https://169.254.169.254/latest/meta-data/",
    "puerto": "https://fcm.googleapis.com:8443/fcm/send/abc",
    "subdominio colado": "https://fcm.googleapis.com.evil.test/fcm/send/abc",
}
RECHAZADOS = [*COLADOS.values(),
    "http://fcm.googleapis.com/fcm/send/abc",
    "https://localhost/x",
    "https://api-interna/x",
    "https://127.0.0.1/x",
    "https://10.0.0.5/x",
    "https://[::1]/x",
    "https://fcm.googleapis.com:443/x",
    "https://evil.test/fcm.googleapis.com",
    "https://evilgoogleapis.com/x",
    "https://googleapis.com/x",
    "https://notify.windows.com/x",
    "https://web.push.apple.com.evil.test/x",
    "https://evil.test@fcm.googleapis.com/x",
    "https://fcm.googleapis.com@evil.test/x",
    "https://evil.test\\@fcm.googleapis.com/x",
    "https://fcm.googleapis.com./x",
    "https://fcm..googleapis.com/x",
    "https://-fcm.googleapis.com/x",
    "https://fcm.googleapis.com%2eevil.test/x",
    "https://\u212a.googleapis.com/x",
    "https://push.ejemplo.test/suscripciones/abc123-ejemplo",
    "https:///x",
    "fcm.googleapis.com/x",
]


@pytest.mark.parametrize("endpoint", PERMITIDOS)
def test_endpoint_de_servicio_push_conocido(endpoint):
    assert modulo_push.endpoint_permitido(endpoint)


@pytest.mark.parametrize("endpoint", RECHAZADOS)
def test_endpoint_fuera_de_la_lista(endpoint):
    assert not modulo_push.endpoint_permitido(endpoint)


@pytest.mark.parametrize("endpoint", COLADOS.values(), ids=COLADOS.keys())
def test_suscribir_con_un_servicio_no_permitido_es_validacion(cliente, repo, endpoint):
    r = cliente.post("/v1/notificaciones/suscripcion", json=SUSCRIPCION | {"endpoint": endpoint})
    assert error(r, 422, "VALIDACION")["mensaje"] == MENSAJE_SERVICIO_NO_PERMITIDO
    assert repo.suscripciones == {} and repo.confirmaciones == 0
    # Borrarla sí se puede (no sale nada a la red): así se limpia una guardada antes de la lista.
    assert cliente.request("DELETE", "/v1/notificaciones/suscripcion",
                           json=SUSCRIPCION | {"endpoint": endpoint}).status_code == 204


def test_el_ejemplo_del_contrato_ya_no_se_acepta(cliente, repo):
    r = cliente.post("/v1/notificaciones/suscripcion", json=ejemplo("suscripcion_push"))
    error(r, 422, "VALIDACION")
    assert repo.suscripciones == {}


def test_suscripcion_sin_expiration_time_sirve(cliente, repo):
    sin = {k: v for k, v in SUSCRIPCION.items() if k != "expirationTime"}
    assert cliente.post("/v1/notificaciones/suscripcion", json=sin).status_code == 204


def test_quedan_solo_las_suscripciones_mas_recientes(cliente, repo):
    for n in range(MAX_SUSCRIPCIONES + 2):
        cliente.post("/v1/notificaciones/suscripcion", json=suscripcion(n))
    assert sorted(repo.suscripciones) == sorted(suscripcion(n)["endpoint"] for n in range(2, MAX_SUSCRIPCIONES + 2))


# POST /v1/interno/notificaciones/despachar ----------------------------------------------------


def despachar(cliente: TestClient, secreto: str | None = SECRETO):
    return cliente.post("/v1/interno/notificaciones/despachar",
                        headers={"X-Cron-Secreto": secreto} if secreto is not None else {})


def test_despachar_sin_cron_secreto_no_disponible(cliente, repo):
    error(despachar(cliente), 503, "NO_DISPONIBLE")
    assert repo.confirmaciones == 0


@pytest.mark.parametrize("secreto", [None, "", "otro", SECRETO + "x", SECRETO.upper(), SECRETO[:-1]])
def test_despachar_con_otro_secreto_401(cliente, entorno, repo, secreto):
    entorno(CRON_SECRETO=SECRETO)
    error(despachar(cliente, secreto), 401, "NO_AUTENTICADO")
    assert repo.confirmaciones == 0


def test_despachar_no_pide_token_de_persona(repo, ctx, entorno):
    """El cron no manda Authorization: basta el secreto."""
    entorno(CRON_SECRETO=SECRETO)
    app.dependency_overrides[repositorio_notificaciones] = lambda: repo
    app.dependency_overrides[instante_actual] = lambda: ctx.ahora
    app.dependency_overrides[enviador_push] = lambda: None
    try:
        r = despachar(TestClient(app))
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 200, r.text


def candidato(perfil: Perfil, **cambios) -> Candidato:
    base = {"perfil_id": perfil.id, "racha": 0, "ultima_practica": None, "recordatorio_activo": True,
            "hora_recordatorio": None, "push_activo": False, "recordatorio_hoy": False, "racha_hoy": False}
    return Candidato(**(base | cambios))


def test_despachar_crea_avisos_y_manda_push(cliente, entorno, repo, ctx):
    entorno(CRON_SECRETO=SECRETO)
    ayer = date(2026, 12, 11)
    repo.candidatos_ = [
        candidato(USUARIO, racha=12, ultima_practica=ayer, hora_recordatorio=19, push_activo=True),
        candidato(OTRO, hora_recordatorio=19, push_activo=False),
    ]
    for endpoint in ("https://fcm.googleapis.com/fcm/send/laura-1", "https://fcm.googleapis.com/fcm/send/laura-410"):
        repo.suscripciones[endpoint] = SuscripcionFalsa(USUARIO.id, endpoint, "BClave", "auth", None, 0)
    repo.suscripciones["https://fcm.googleapis.com/fcm/send/pedro"] = SuscripcionFalsa(OTRO.id, "https://fcm.googleapis.com/fcm/send/pedro",
                                                                            "BClave", "auth", None, 0)

    cuerpo = despachar(cliente).json()
    assert cuerpo == {"fecha": "2026-12-12", "hora": 19, "ocupado": False, "recordatorios": 2, "rachas_en_riesgo": 1,
                      "push_disponible": True, "push_enviados": 2, "push_fallidos": 0, "push_bloqueados": 0,
                      "suscripciones_borradas": 1}
    tipos = sorted((d, f.tipo) for d, f in repo.notificaciones.values())
    assert tipos == sorted([(USUARIO.id, "recordatorio"), (USUARIO.id, "racha_en_riesgo"), (OTRO.id, "recordatorio")])
    for _, f in repo.notificaciones.values():
        cumple("notificacion", {"id": str(f.id), "tipo": f.tipo, "titulo": f.titulo, "cuerpo": f.cuerpo, "url": f.url,
                                "creada": f.creada.isoformat(), "leida": False})
    racha = next(f for _, f in repo.notificaciones.values() if f.tipo == "racha_en_riesgo")
    assert racha.titulo == "¡Tu racha de 12 días está en riesgo!" and racha.url == "/inicio"
    # Push solo a Laura (push_activo), a sus dos navegadores, con el aviso que se guardó.
    enviados = ctx.enviador.enviados
    assert sorted(e for e, _ in enviados) == sorted(["https://fcm.googleapis.com/fcm/send/laura-1"] * 2
                                                    + ["https://fcm.googleapis.com/fcm/send/laura-410"] * 2)
    assert {d["id"] for _, d in enviados} == {str(f.id) for d_, f in repo.notificaciones.values() if d_ == USUARIO.id}
    assert all(set(d) == {"id", "tipo", "titulo", "cuerpo", "url"} for _, d in enviados)
    assert sorted(repo.suscripciones) == ["https://fcm.googleapis.com/fcm/send/laura-1", "https://fcm.googleapis.com/fcm/send/pedro"]

    # Una hora después el mismo día: el recordatorio era a las 7 y la racha ya se avisó.
    ctx.ahora = AHORA + timedelta(hours=1)
    ctx.enviador.enviados.clear()
    cuerpo = despachar(cliente).json()
    assert (cuerpo["recordatorios"], cuerpo["rachas_en_riesgo"], cuerpo["push_enviados"]) == (0, 0, 0)
    assert len(repo.notificaciones) == 3 and ctx.enviador.enviados == []


def test_despachar_dos_veces_la_misma_hora_no_repite(cliente, entorno, repo):
    entorno(CRON_SECRETO=SECRETO)
    repo.candidatos_ = [candidato(USUARIO, racha=3, ultima_practica=date(2026, 12, 11), hora_recordatorio=19)]
    assert despachar(cliente).json()["recordatorios"] == 1
    cuerpo = despachar(cliente).json()
    assert (cuerpo["recordatorios"], cuerpo["rachas_en_riesgo"]) == (0, 0)
    assert len(repo.notificaciones) == 2


def test_despachar_sin_vapid_deja_los_avisos_solo_en_la_app(cliente, entorno, repo, ctx):
    entorno(CRON_SECRETO=SECRETO)
    ctx.enviador = None
    repo.candidatos_ = [candidato(USUARIO, hora_recordatorio=19, push_activo=True)]
    repo.suscripciones["https://fcm.googleapis.com/fcm/send/laura"] = SuscripcionFalsa(USUARIO.id, "https://fcm.googleapis.com/fcm/send/laura",
                                                                            "BClave", "auth", None, 0)
    cuerpo = despachar(cliente).json()
    assert cuerpo["push_disponible"] is False and cuerpo["recordatorios"] == 1
    assert (cuerpo["push_enviados"], cuerpo["push_fallidos"], cuerpo["suscripciones_borradas"]) == (0, 0, 0)
    assert len(repo.suscripciones) == 1


def test_despachar_cuenta_los_push_fallidos_sin_borrar(cliente, entorno, repo, ctx):
    entorno(CRON_SECRETO=SECRETO)
    repo.candidatos_ = [candidato(USUARIO, hora_recordatorio=19, push_activo=True)]
    for endpoint in ("https://fcm.googleapis.com/fcm/send/a-500", "https://fcm.googleapis.com/fcm/send/b-404"):
        repo.suscripciones[endpoint] = SuscripcionFalsa(USUARIO.id, endpoint, "BClave", "auth", None, 0)
    cuerpo = despachar(cliente).json()
    assert (cuerpo["push_enviados"], cuerpo["push_fallidos"], cuerpo["suscripciones_borradas"]) == (0, 1, 1)
    assert list(repo.suscripciones) == ["https://fcm.googleapis.com/fcm/send/a-500"]


def test_despachar_no_envia_a_servicios_fuera_de_la_lista_y_los_borra(cliente, entorno, repo, ctx):
    """Una suscripción guardada antes de la lista (o metida a mano en la base) no recibe nada y se borra."""
    entorno(CRON_SECRETO=SECRETO)
    repo.candidatos_ = [candidato(USUARIO, hora_recordatorio=19, push_activo=True)]
    bueno = FCM + "laura"
    for endpoint in (bueno, *COLADOS.values()):
        repo.suscripciones[endpoint] = SuscripcionFalsa(USUARIO.id, endpoint, "BClave", "auth", None, 0)
    cuerpo = despachar(cliente).json()
    assert (cuerpo["push_enviados"], cuerpo["push_bloqueados"], cuerpo["suscripciones_borradas"]) == (1, 4, 4)
    assert [e for e, _ in ctx.enviador.enviados] == [bueno]
    assert list(repo.suscripciones) == [bueno]


def test_despachar_ocupado_no_hace_nada(cliente, entorno, repo):
    entorno(CRON_SECRETO=SECRETO)
    repo.libre = False
    repo.candidatos_ = [candidato(USUARIO, hora_recordatorio=19)]
    cuerpo = despachar(cliente).json()
    assert cuerpo["ocupado"] is True and cuerpo["recordatorios"] == 0 and repo.notificaciones == {}


def test_despachar_no_aparece_en_openapi():
    rutas = app.openapi()["paths"]
    assert "/v1/interno/notificaciones/despachar" not in rutas
    assert {"/v1/notificaciones", "/v1/notificaciones/{notificacion_id}/leida", "/v1/notificaciones/preferencias",
            "/v1/notificaciones/clave", "/v1/notificaciones/suscripcion"} <= set(rutas)


# Consultas reales: solo se compilan (se ejecutan en test_notificaciones_integracion.py) --------


class SesionQueCompila:
    """Hace de Session: compila cada sentencia para Postgres y devuelve resultados vacíos."""

    def __init__(self):
        self.sql: list[str] = []

    def execute(self, sentencia, parametros=None):
        self.sql.append(str(sentencia.compile(dialect=postgresql.dialect())))
        return self

    def first(self):
        return None

    def all(self):
        return []

    def mappings(self):
        return self

    def scalar_one(self):
        return 0

    def commit(self):
        pass


def test_las_consultas_compilan_para_postgres():
    s = SesionQueCompila()
    repo = RepositorioNotificaciones(s)  # type: ignore[arg-type]
    repo.listar(USUARIO.id, 50)
    repo.contar_sin_leer(USUARIO.id)
    repo.marcar_leida(USUARIO.id, uuid.uuid4(), AHORA)
    repo.preferencias(USUARIO.id)
    repo.guardar_preferencias(USUARIO.id, PreferenciasNotificacion.model_validate(ejemplo("preferencias_notificacion")),
                              AHORA)
    repo.guardar_suscripcion(USUARIO.id, SuscripcionPush.model_validate(SUSCRIPCION), "Navegador")
    repo.borrar_suscripcion(USUARIO.id, SUSCRIPCION["endpoint"])
    repo.bloquear_despacho()
    repo.candidatos(momento_en_bogota(AHORA))
    repo.crear_avisos([NuevoAviso(USUARIO.id, "recordatorio", "Hola", "Practica", "/inicio", id=uuid.uuid4())], AHORA)
    repo.suscripciones_de([USUARIO.id])
    sql = "\n".join(s.sql)
    assert "pg_try_advisory_xact_lock" in sql
    assert "ON CONFLICT (endpoint) DO UPDATE" in sql and "ON CONFLICT (perfil_id) DO UPDATE" in sql
    assert "coalesce(notificaciones.leida_en" in sql
    assert len(s.sql) == 12


def test_candidatos_solo_usuarios_sin_practicar_y_racha_solo_en_la_tarde():
    tarde = str(consulta_candidatos(momento_en_bogota(AHORA)).compile(dialect=postgresql.dialect(),
                                                                      compile_kwargs={"literal_binds": True}))
    assert "perfiles.rol = 'usuario'" in tarde
    assert "juego.ultima_practica < '2026-12-12'" in tarde
    assert "juego.ultima_practica = '2026-12-11'" in tarde and "juego.racha > 0" in tarde
    assert "preferencias_notificacion.hora_recordatorio = 19" in tarde
    manana = str(consulta_candidatos(momento_en_bogota(AHORA - timedelta(hours=12))).compile(
        dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))
    assert "juego.racha > 0" not in manana and "hora_recordatorio = 7" in manana


# El push de verdad (pywebpush), sin red -------------------------------------------------------


@dataclass
class RespuestaFalsa:
    status_code: int
    reason: str = ""
    text: str = ""
    headers: dict = field(default_factory=dict)


@dataclass
class SesionHttpFalsa:
    """Hace de requests.Session: guarda cada POST y responde con el estado que diga `estados[endpoint]`."""

    estados: dict[str, int] = field(default_factory=dict)
    pedidos: list[dict] = field(default_factory=list)
    falla: Exception | None = None

    def post(self, url, timeout=None, data=None, headers=None):
        if self.falla:
            raise self.falla
        self.pedidos.append({"url": url, "timeout": timeout, "data": data, "headers": dict(headers)})
        return RespuestaFalsa(self.estados.get(url, 201))


def suscripcion_real(endpoint: str) -> tuple[SuscripcionGuardada, ec.EllipticCurvePrivateKey, bytes]:
    llave, _, publica = llaves_p256()
    auth = b"0123456789abcdef"
    return SuscripcionGuardada(USUARIO.id, endpoint, publica, b64url(auth)), llave, auth


def test_enviador_webpush_cifra_y_firma(entorno):
    import http_ece

    _, privada, publica = llaves_p256()
    http = SesionHttpFalsa(estados={"https://updates.push.services.mozilla.com/wpush/v2/b": 410,
                                    FCM + "c": 404, FCM + "d": 500})
    enviador = modulo_push.EnviadorWebPush(privada, "mailto:soporte@ejemplo.test", sesion_http=http)
    datos = {"id": None, "tipo": "recordatorio", "titulo": "¡Es hora de practicar!", "cuerpo": "Ya.", "url": "/inicio"}

    s, llave, auth = suscripcion_real("https://fcm.googleapis.com/fcm/send/a")
    assert enviador.enviar(s, datos) == "enviado"
    pedido = http.pedidos[-1]
    assert pedido["url"] == s.endpoint and pedido["timeout"] == modulo_push.ESPERA_S
    assert pedido["headers"]["ttl"] == str(modulo_push.TTL_S)
    assert pedido["headers"]["content-encoding"] == "aes128gcm"
    # Solo el navegador (con su llave privada y su auth) puede leer el aviso.
    claro = http_ece.decrypt(pedido["data"], private_key=llave, auth_secret=auth, version="aes128gcm")
    assert json.loads(claro) == datos
    # La firma VAPID es para el servicio push de ese endpoint, con la llave pública configurada.
    autorizacion = pedido["headers"]["authorization"]
    assert autorizacion.startswith("vapid t=") and f"k={publica}" in autorizacion
    token = autorizacion.split("t=")[1].split(",")[0]
    claims = json.loads(base64.urlsafe_b64decode(token.split(".")[1] + "=="))
    assert claims["aud"] == "https://fcm.googleapis.com" and claims["sub"] == "mailto:soporte@ejemplo.test"
    firmado, firma = token.rsplit(".", 1)
    crudo = base64.urlsafe_b64decode(firma + "==")
    der = encode_dss_signature(int.from_bytes(crudo[:32], "big"), int.from_bytes(crudo[32:], "big"))
    ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), base64.urlsafe_b64decode(publica + "==")).verify(
        der, firmado.encode(), ec.ECDSA(hashes.SHA256()))  # lanza InvalidSignature si no es de la llave configurada

    # Otro servicio push: el `aud` cambia (pywebpush no se queda con el del primero).
    otro, _, _ = suscripcion_real("https://updates.push.services.mozilla.com/wpush/v2/b")
    assert enviador.enviar(otro, datos) == "vencida"
    token = http.pedidos[-1]["headers"]["authorization"].split("t=")[1].split(",")[0]
    assert json.loads(base64.urlsafe_b64decode(token.split(".")[1] + "=="))["aud"] == "https://updates.push.services.mozilla.com"

    assert enviador.enviar(suscripcion_real("https://fcm.googleapis.com/fcm/send/c")[0], datos) == "vencida"
    assert enviador.enviar(suscripcion_real("https://fcm.googleapis.com/fcm/send/d")[0], datos) == "fallido"
    # Llaves de la suscripción que no sirven: falla, sin lanzar.
    assert enviador.enviar(replace(s, p256dh="BClave"), datos) == "fallido"
    http.falla = ConnectionError("sin red")
    assert enviador.enviar(s, datos) == "fallido"


@pytest.mark.parametrize("endpoint", COLADOS.values(), ids=COLADOS.keys())
def test_enviador_webpush_no_sale_a_servicios_fuera_de_la_lista(endpoint):
    _, privada, _ = llaves_p256()
    http = SesionHttpFalsa()
    enviador = modulo_push.EnviadorWebPush(privada, "mailto:soporte@ejemplo.test", sesion_http=http)
    assert enviador.enviar(suscripcion_real(endpoint)[0], {"titulo": "x"}) == "fallido"
    assert http.pedidos == []


def test_enviador_push_segun_la_configuracion(entorno):
    modulo_push._enviador.cache_clear()
    assert enviador_push() is None
    _, privada, publica = llaves_p256()
    entorno(VAPID_CLAVE_PUBLICA=publica, VAPID_CLAVE_PRIVADA=privada, VAPID_CORREO="soporte@ejemplo.test")
    assert isinstance(enviador_push(), modulo_push.EnviadorWebPush)
    entorno(VAPID_CLAVE_PRIVADA="no-es-una-llave")
    assert enviador_push() is None
    modulo_push._enviador.cache_clear()


@pytest.mark.parametrize(("correo", "sub"), [
    ("soporte@ejemplo.test", "mailto:soporte@ejemplo.test"),
    (" mailto:soporte@ejemplo.test ", "mailto:soporte@ejemplo.test"),
    ("https://cuidadores-play.vercel.app", "https://cuidadores-play.vercel.app"),
])
def test_contacto_vapid(correo, sub):
    assert modulo_push.contacto(correo) == sub


def test_enviar_todos_conserva_el_orden():
    s = [SuscripcionGuardada(USUARIO.id, f"https://fcm.googleapis.com/fcm/send/{n}", "BClave", "auth") for n in
         ("a", "b-410", "c-500", "d")]
    assert modulo_push.enviar_todos(EnviadorFalso(), [(x, {}) for x in s]) == ["enviado", "vencida", "fallido",
                                                                              "enviado"]
    assert modulo_push.enviar_todos(EnviadorFalso(), []) == []


# El cron (api/scripts/cron_notificaciones.sql): se aplica a mano en Supabase -------------------


def test_cron_lee_el_secreto_de_vault_y_no_lo_escribe():
    sql = (RAIZ / "api" / "scripts" / "cron_notificaciones.sql").read_text(encoding="utf-8")
    codigo = "\n".join(linea for linea in sql.splitlines() if not linea.lstrip().startswith("--"))
    assert "cron.schedule(\n  'despachar-notificaciones',\n  '0 * * * *'," in codigo  # cada hora
    assert "url := 'https://cuidadores-api.vercel.app/v1/interno/notificaciones/despachar'" in codigo
    assert ("'X-Cron-Secreto', (select decrypted_secret from vault.decrypted_secrets where name = 'cron_secreto')"
            in codigo)
    assert "net.http_post(" in codigo and "create extension if not exists pg_net" in codigo
    # Ningún valor de secreto escrito: el único texto entre comillas junto al encabezado es su nombre.
    assert codigo.count("X-Cron-Secreto") == 1 and "vault.create_secret" not in codigo

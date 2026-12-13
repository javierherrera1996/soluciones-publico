"""Rutas de práctica del sprint 1 (HAC-8): /v1/yo, /v1/casos/siguiente, /v1/respuestas, autoevaluación y /v1/juego.

Sin base: `usuario_actual`, el repositorio y la fecha de hoy se reemplazan con `app.dependency_overrides`.
Cada salida se valida contra su schema de `contratos/`. Las consultas SQL reales se prueban en
`test_practica_integracion.py` (con un Postgres local) y aquí solo se compilan.
"""

import inspect
import itertools
import json
import os
import re
import subprocess
import sys
import uuid
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from sqlalchemy.dialects import postgresql

from app.auth import usuario_actual
from app.esquemas import Perfil
from app.main import app
from app.motor.servicio import motor_practica
from app.practica.repositorio import FilaJuego, RepositorioPractica, repositorio_practica
from app.routers.practica import fecha_de_hoy

API = Path(__file__).resolve().parents[1]
RAIZ = API.parent
SCHEMAS = RAIZ / "contratos" / "schemas"
EJEMPLO_CASO = json.loads((RAIZ / "contratos" / "ejemplos" / "caso_contenido.json").read_text(encoding="utf-8"))
RUBRICA = json.loads((RAIZ / "contenido" / "rubrica.json").read_text(encoding="utf-8"))


def _validadores() -> dict[str, Draft202012Validator]:
    schemas = {r.name.removesuffix(".schema.json"): json.loads(r.read_text()) for r in SCHEMAS.glob("*.schema.json")}
    registro = Registry().with_resources((s["$id"], Resource.from_contents(s)) for s in schemas.values())
    return {
        nombre: Draft202012Validator(s, registry=registro, format_checker=Draft202012Validator.FORMAT_CHECKER)
        for nombre, s in schemas.items()
    }


VALIDADORES = _validadores()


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


# Personas y datos ficticios ------------------------------------------------------------------

USUARIO = Perfil(
    id=UUID("1f0c6c1e-7a52-4c1b-9d8e-2b6a1d3c4e5f"), correo="laura.gomez@ejemplo.test", nombre="Laura Gómez",
    rol="usuario", proveedor="google", es_demo=False, entidad="Secretaría de Movilidad",
)
OTRO = Perfil(
    id=UUID("2a1b3c4d-5e6f-4a7b-8c9d-0e1f2a3b4c5d"), correo="pedro.ruiz@ejemplo.test", nombre="Pedro Ruiz",
    rol="usuario", proveedor="azure", es_demo=False, entidad=None,
)
SIN_SERVIDOR = Perfil(
    id=UUID("3b2c4d5e-6f7a-4b8c-9d0e-1f2a3b4c5d6e"), correo="ana.torres@ejemplo.test", nombre="Ana Torres",
    rol="usuario", proveedor="google", es_demo=False, entidad=None,
)
ADMIN = Perfil(
    id=UUID("6b8e2f4a-1c3d-4e5f-8a9b-0c1d2e3f4a5b"), correo="marta.ruiz@ejemplo.test", nombre="Marta Ruiz",
    rol="admin", proveedor="azure", es_demo=False, entidad=None,
)
ADMIN_DEMO = Perfil(
    id=UUID("0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d"), correo="admin.demo@ejemplo.test", nombre=None,
    rol="admin", proveedor="email", es_demo=True, entidad=None,
)
SERVIDOR_USUARIO = UUID("aaaaaaaa-0000-4000-8000-000000000001")
SERVIDOR_OTRO = UUID("aaaaaaaa-0000-4000-8000-000000000002")

HOY = date(2026, 12, 12)
AYER, ANTEAYER = HOY - timedelta(days=1), HOY - timedelta(days=2)
AUTOEVALUACION = {"empatia": 1, "claridad": 0.5, "solucion": 1, "plazo": 0}


def caso(id_: str, orden: int, **cambios) -> dict[str, Any]:
    return EJEMPLO_CASO | {"id": id_, "orden": orden, "respuesta_modelo": f"Respuesta modelo de {id_}."} | cambios


CASOS = [  # desordenados a propósito: manda `orden`
    caso("caso-tercero", 3, perfil=None),
    caso("caso-primero", 1),
    caso("caso-segundo", 2, canal="telefono"),
]


@dataclass
class RespuestaGuardada:
    servidor_id: UUID
    caso_id: str
    texto: str
    creado: int
    autoevaluacion: dict[str, float] | None = None


@dataclass
class RepositorioFalso:
    """Los mismos métodos de RepositorioPractica, en memoria. `creado` es un contador: más alto, más reciente."""

    casos: dict[str, dict[str, Any]] = field(default_factory=lambda: {c["id"]: c for c in CASOS})
    rubrica_criterios: list[dict[str, Any]] | None = field(default_factory=lambda: RUBRICA["criterios"])
    servidores: dict[UUID, UUID | None] = field(
        default_factory=lambda: {USUARIO.id: SERVIDOR_USUARIO, OTRO.id: SERVIDOR_OTRO, SIN_SERVIDOR.id: None}
    )
    juegos: dict[UUID, FilaJuego] = field(
        default_factory=lambda: {s: FilaJuego(0, None, 0, 0) for s in (SERVIDOR_USUARIO, SERVIDOR_OTRO)}
    )
    respuestas: dict[UUID, RespuestaGuardada] = field(default_factory=dict)
    alias: dict[UUID, str] = field(default_factory=dict)
    confirmaciones: int = 0
    _reloj: itertools.count = field(default_factory=itertools.count)

    def servidor_de(self, perfil_id: UUID, bloquear: bool = False) -> UUID | None:
        return self.servidores.get(perfil_id)

    def crear_servidor(self, perfil_id: UUID, alias: str) -> UUID:
        servidor_id = uuid.uuid4()
        self.servidores[perfil_id], self.alias[servidor_id] = servidor_id, alias
        self.juegos.setdefault(servidor_id, FilaJuego(0, None, 0, 0))
        return servidor_id

    def juego_de(self, servidor_id: UUID, bloquear: bool = False) -> FilaJuego | None:
        return self.juegos.get(servidor_id)

    def guardar_racha(self, servidor_id: UUID, racha: int, ultima_practica: date) -> None:
        actual = self.juegos.get(servidor_id, FilaJuego(0, None, 0, 0))
        self.juegos[servidor_id] = FilaJuego(racha, ultima_practica, actual.xp_total, actual.xp_semana)

    def caso_siguiente(self, servidor_id: UUID | None) -> dict[str, Any] | None:
        ultima: dict[str, int] = {}
        for r in self.respuestas.values():
            if r.servidor_id == servidor_id:
                ultima[r.caso_id] = max(ultima.get(r.caso_id, -1), r.creado)
        if not self.casos:
            return None
        elegido = min(self.casos.values(), key=lambda c: (c["id"] in ultima, ultima.get(c["id"], 0), c["orden"]))
        columnas = ("id", "titulo", "habilidades", "enunciado", "canal", "perfil", "dificultad_b")
        return {k: elegido.get(k) for k in columnas}

    def respuesta_modelo(self, caso_id: str) -> str | None:
        return self.casos[caso_id]["respuesta_modelo"] if caso_id in self.casos else None

    def rubrica(self) -> list[dict[str, Any]] | None:
        return self.rubrica_criterios

    def crear_respuesta(self, servidor_id: UUID, caso_id: str, texto: str) -> UUID:
        respuesta_id = uuid.uuid4()
        self.respuestas[respuesta_id] = RespuestaGuardada(servidor_id, caso_id, texto, next(self._reloj))
        return respuesta_id

    def estado_respuesta(self, respuesta_id: UUID, servidor_id: UUID) -> str:
        r = self.respuestas.get(respuesta_id)
        if r is None or r.servidor_id != servidor_id:
            return "no_existe"
        return "pendiente" if r.autoevaluacion is None else "evaluada"

    def guardar_autoevaluacion(self, respuesta_id: UUID, valores: dict[str, float]) -> None:
        self.respuestas[respuesta_id].autoevaluacion = valores

    def confirmar(self) -> None:
        self.confirmaciones += 1


@dataclass
class Contexto:
    perfil: Perfil = field(default_factory=lambda: USUARIO)
    hoy: date = HOY


@pytest.fixture
def repo() -> RepositorioFalso:
    return RepositorioFalso()


@pytest.fixture
def ctx() -> Contexto:
    return Contexto()


@pytest.fixture
def cliente(repo, ctx) -> TestClient:
    app.dependency_overrides[usuario_actual] = lambda: ctx.perfil
    app.dependency_overrides[repositorio_practica] = lambda: repo
    app.dependency_overrides[fecha_de_hoy] = lambda: ctx.hoy
    app.dependency_overrides[motor_practica] = lambda: SimpleNamespace(autoevaluacion=lambda *_: None)  # test_motor_*
    yield TestClient(app)
    app.dependency_overrides.clear()


def responder(cliente: TestClient, caso_id: str, texto: str = "Entiendo su molestia. Le explico el paso.") -> dict:
    return ok(cliente.post("/v1/respuestas", json={"caso_id": caso_id, "texto": texto}), "respuesta_creada")


def autoevaluar(cliente: TestClient, respuesta_id: str, valores: dict | None = None):
    return cliente.post(f"/v1/respuestas/{respuesta_id}/autoevaluacion", json=valores or AUTOEVALUACION)


RUTAS_PRACTICA = [
    ("get", "/v1/casos/siguiente", None),
    ("post", "/v1/respuestas", {"caso_id": "caso-primero", "texto": "Hola"}),
    ("post", f"/v1/respuestas/{uuid.uuid4()}/autoevaluacion", AUTOEVALUACION),
    ("get", "/v1/juego", None),
]


# Permisos -------------------------------------------------------------------------------------


@pytest.mark.parametrize(("metodo", "ruta", "cuerpo"), [*RUTAS_PRACTICA, ("get", "/v1/yo", None)])
def test_sin_token_401(metodo, ruta, cuerpo, repo):
    app.dependency_overrides[repositorio_practica] = lambda: repo
    try:
        r = TestClient(app).request(metodo, ruta, json=cuerpo)
    finally:
        app.dependency_overrides.clear()
    error(r, 401, "NO_AUTENTICADO")


@pytest.mark.parametrize("admin", [ADMIN, ADMIN_DEMO], ids=["admin", "admin_demo"])
@pytest.mark.parametrize(("metodo", "ruta", "cuerpo"), RUTAS_PRACTICA)
def test_admin_en_practica_403(cliente, ctx, repo, admin, metodo, ruta, cuerpo):
    ctx.perfil = admin
    error(cliente.request(metodo, ruta, json=cuerpo), 403, "SIN_PERMISO")
    assert repo.respuestas == {} and repo.confirmaciones == 0


def test_admin_con_cuerpo_invalido_tambien_403(cliente, ctx):
    """El rol se revisa antes que la entrada."""
    ctx.perfil = ADMIN
    error(cliente.post("/v1/respuestas", json={"nada": 1}), 403, "SIN_PERMISO")


# GET /v1/yo -----------------------------------------------------------------------------------


def test_yo_usuario(cliente, repo):
    repo.juegos[SERVIDOR_USUARIO] = FilaJuego(racha=4, ultima_practica=AYER, xp_total=30, xp_semana=10)
    cuerpo = ok(cliente.get("/v1/yo"), "yo")
    assert cuerpo["perfil"] == cumple("perfil", json.loads(USUARIO.model_dump_json()))
    assert cuerpo["juego"] == {"racha": 4, "xp_total": 30, "xp_semana": 10, "meta_diaria": 100, "xp_hoy": 0,
                               "liga": "bronce"}


@pytest.mark.parametrize("admin", [ADMIN, ADMIN_DEMO], ids=["admin", "admin_demo"])
def test_yo_admin_juego_null(cliente, ctx, admin):
    ctx.perfil = admin
    cuerpo = ok(cliente.get("/v1/yo"), "yo")
    assert cuerpo["juego"] is None
    assert cuerpo["perfil"]["rol"] == "admin" and cuerpo["perfil"]["id"] == str(admin.id)


def test_yo_usuario_sin_servidor_juego_en_cero(cliente, ctx):
    ctx.perfil = SIN_SERVIDOR
    juego = ok(cliente.get("/v1/yo"), "yo")["juego"]
    assert juego == {"racha": 0, "xp_total": 0, "xp_semana": 0, "meta_diaria": 100, "xp_hoy": 0, "liga": "bronce"}


# GET /v1/casos/siguiente ----------------------------------------------------------------------


def siguiente(cliente: TestClient) -> dict:
    cuerpo = ok(cliente.get("/v1/casos/siguiente"), "caso")
    assert "respuesta_modelo" not in cuerpo and "orden" not in cuerpo
    return cuerpo


def test_caso_siguiente_sin_respuesta_modelo(cliente):
    cuerpo = siguiente(cliente)
    original = next(c for c in CASOS if c["id"] == "caso-primero")
    assert cuerpo == {k: v for k, v in original.items() if k not in ("respuesta_modelo", "orden")}


def test_caso_siguiente_orden_fijo_y_luego_el_mas_antiguo(cliente, ctx):
    assert siguiente(cliente)["id"] == "caso-primero"
    responder(cliente, "caso-primero")
    assert siguiente(cliente)["id"] == "caso-segundo"
    responder(cliente, "caso-segundo")
    assert siguiente(cliente)["id"] == "caso-tercero"
    responder(cliente, "caso-tercero")
    # Ya respondió todos: vuelve el que respondió hace más tiempo.
    assert siguiente(cliente)["id"] == "caso-primero"
    responder(cliente, "caso-primero")
    assert siguiente(cliente)["id"] == "caso-segundo"
    # Las respuestas de otra persona no cuentan.
    ctx.perfil = OTRO
    assert siguiente(cliente)["id"] == "caso-primero"


def test_caso_siguiente_cuenta_la_respuesta_aunque_no_tenga_autoevaluacion(cliente, repo):
    responder(cliente, "caso-primero")
    assert all(r.autoevaluacion is None for r in repo.respuestas.values())
    assert siguiente(cliente)["id"] == "caso-segundo"


def test_caso_sin_perfil_lo_omite(cliente):
    for id_ in ("caso-primero", "caso-segundo"):
        responder(cliente, id_)
    cuerpo = siguiente(cliente)
    assert cuerpo["id"] == "caso-tercero" and "perfil" not in cuerpo


def test_caso_siguiente_sin_casos_404(cliente, repo):
    repo.casos.clear()
    error(cliente.get("/v1/casos/siguiente"), 404, "NO_ENCONTRADO")


def test_caso_siguiente_usuario_sin_servidor(cliente, ctx):
    ctx.perfil = SIN_SERVIDOR
    assert siguiente(cliente)["id"] == "caso-primero"


# POST /v1/respuestas --------------------------------------------------------------------------


def test_crear_respuesta(cliente, repo):
    cuerpo = responder(cliente, "caso-segundo", "Entiendo. Le ayudo ya.")
    assert cuerpo["respuesta_modelo"] == "Respuesta modelo de caso-segundo."
    assert cuerpo["rubrica"] == RUBRICA
    guardada = repo.respuestas[UUID(cuerpo["respuesta_id"])]
    assert (guardada.servidor_id, guardada.caso_id, guardada.texto) == (SERVIDOR_USUARIO, "caso-segundo",
                                                                        "Entiendo. Le ayudo ya.")
    assert guardada.autoevaluacion is None and repo.confirmaciones == 1


def test_crear_respuesta_caso_inexistente_404(cliente, repo):
    error(cliente.post("/v1/respuestas", json={"caso_id": "caso-no-existe", "texto": "Hola"}), 404, "NO_ENCONTRADO")
    assert repo.respuestas == {} and repo.confirmaciones == 0


def test_crear_respuesta_sin_rubrica_cargada_404_sin_guardar(cliente, repo):
    repo.rubrica_criterios = None
    cuerpo = error(cliente.post("/v1/respuestas", json={"caso_id": "caso-primero", "texto": "Hola"}), 404,
                   "NO_ENCONTRADO")
    assert "rúbrica" in cuerpo["mensaje"]
    assert repo.respuestas == {} and repo.confirmaciones == 0


@pytest.mark.parametrize(
    "cuerpo",
    [
        {},
        {"caso_id": "caso-primero"},
        {"texto": "Hola"},
        {"caso_id": "caso-primero", "texto": ""},
        {"caso_id": "caso-primero", "texto": "a" * 2001},
        {"caso_id": "caso-primero", "texto": "Hola", "servidor_id": str(SERVIDOR_OTRO)},
        {"caso_id": 7, "texto": "Hola"},
    ],
)
def test_crear_respuesta_entrada_invalida_422(cliente, repo, cuerpo):
    error(cliente.post("/v1/respuestas", json=cuerpo), 422, "VALIDACION")
    assert repo.respuestas == {}


def test_texto_de_2000_caracteres_sirve(cliente):
    responder(cliente, "caso-primero", "a" * 2000)


def test_usuario_sin_servidor_lo_crea_al_responder(cliente, ctx, repo):
    ctx.perfil = SIN_SERVIDOR
    cuerpo = responder(cliente, "caso-primero")
    servidor_id = repo.servidores[SIN_SERVIDOR.id]
    assert servidor_id is not None and repo.alias[servidor_id] == "Ana"
    assert repo.respuestas[UUID(cuerpo["respuesta_id"])].servidor_id == servidor_id
    assert ok(autoevaluar(cliente, cuerpo["respuesta_id"]), "estado_juego")["racha"] == 1


# POST /v1/respuestas/{id}/autoevaluacion ------------------------------------------------------


def test_autoevaluacion_guarda_y_devuelve_estado_juego(cliente, repo):
    respuesta_id = responder(cliente, "caso-primero")["respuesta_id"]
    estado = ok(autoevaluar(cliente, respuesta_id), "estado_juego")
    assert estado == {"racha": 1, "xp_total": 0, "xp_semana": 0, "meta_diaria": 100, "xp_hoy": 0, "liga": "bronce"}
    guardada = repo.respuestas[UUID(respuesta_id)].autoevaluacion
    assert guardada == AUTOEVALUACION and isinstance(guardada["empatia"], int)
    assert repo.juegos[SERVIDOR_USUARIO].ultima_practica == HOY


def test_autoevaluacion_racha_sube_no_duplica_y_se_reinicia(cliente, ctx, repo):
    def completar_caso() -> int:
        respuesta_id = responder(cliente, siguiente(cliente)["id"])["respuesta_id"]
        return ok(autoevaluar(cliente, respuesta_id), "estado_juego")["racha"]

    assert completar_caso() == 1
    assert completar_caso() == 1  # mismo día: no suma
    ctx.hoy = HOY + timedelta(days=1)
    assert completar_caso() == 2
    ctx.hoy = HOY + timedelta(days=2)
    assert completar_caso() == 3
    ctx.hoy = HOY + timedelta(days=4)  # se saltó un día
    assert completar_caso() == 1
    assert repo.juegos[SERVIDOR_USUARIO].ultima_practica == HOY + timedelta(days=4)


def test_autoevaluacion_de_respuesta_ajena_404(cliente, ctx, repo):
    ctx.perfil = OTRO
    ajena = responder(cliente, "caso-primero")["respuesta_id"]
    ctx.perfil = USUARIO
    error(autoevaluar(cliente, ajena), 404, "NO_ENCONTRADO")
    assert repo.respuestas[UUID(ajena)].autoevaluacion is None
    assert repo.juegos[SERVIDOR_USUARIO].racha == 0 and repo.juegos[SERVIDOR_OTRO].racha == 0


def test_autoevaluacion_de_respuesta_inexistente_404(cliente):
    error(autoevaluar(cliente, str(uuid.uuid4())), 404, "NO_ENCONTRADO")


def test_autoevaluacion_sin_servidor_404(cliente, ctx):
    ctx.perfil = SIN_SERVIDOR
    error(autoevaluar(cliente, str(uuid.uuid4())), 404, "NO_ENCONTRADO")


def test_autoevaluacion_id_que_no_es_uuid_422(cliente):
    error(autoevaluar(cliente, "no-es-un-uuid"), 422, "VALIDACION")


def test_autoevaluacion_repetida_no_cambia_nada(cliente, ctx, repo):
    respuesta_id = responder(cliente, "caso-primero")["respuesta_id"]
    primero = ok(autoevaluar(cliente, respuesta_id), "estado_juego")
    ctx.hoy = HOY + timedelta(days=1)  # al día siguiente, reautoevaluar la misma respuesta no cuenta como práctica
    otra = {"empatia": 0, "claridad": 0, "solucion": 0, "plazo": 0}
    segundo = ok(autoevaluar(cliente, respuesta_id, otra), "estado_juego")
    assert segundo == primero
    assert repo.respuestas[UUID(respuesta_id)].autoevaluacion == AUTOEVALUACION
    assert repo.juegos[SERVIDOR_USUARIO] == FilaJuego(1, HOY, 0, 0)


@pytest.mark.parametrize(
    "cambio",
    [
        {"empatia": 0.3},
        {"empatia": "1"},
        {"empatia": True},
        {"empatia": None},
        {"empatia": 2},
        {"otro": 1},
    ],
)
def test_autoevaluacion_invalida_422(cliente, repo, cambio):
    respuesta_id = responder(cliente, "caso-primero")["respuesta_id"]
    error(autoevaluar(cliente, respuesta_id, AUTOEVALUACION | cambio), 422, "VALIDACION")
    assert repo.respuestas[UUID(respuesta_id)].autoevaluacion is None


def test_autoevaluacion_incompleta_422(cliente):
    respuesta_id = responder(cliente, "caso-primero")["respuesta_id"]
    falta_plazo = {k: v for k, v in AUTOEVALUACION.items() if k != "plazo"}
    error(autoevaluar(cliente, respuesta_id, falta_plazo), 422, "VALIDACION")


def test_autoevaluacion_acepta_1_0_y_lo_guarda_como_entero(cliente, repo):
    respuesta_id = responder(cliente, "caso-primero")["respuesta_id"]
    ok(autoevaluar(cliente, respuesta_id, {"empatia": 1.0, "claridad": 0.0, "solucion": 0.5, "plazo": 1}),
       "estado_juego")
    assert repo.respuestas[UUID(respuesta_id)].autoevaluacion == {"empatia": 1, "claridad": 0, "solucion": 0.5,
                                                                  "plazo": 1}


# GET /v1/juego --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("ultima", "racha_mostrada"),
    [(HOY, 5), (AYER, 5), (ANTEAYER, 0), (None, 0)],
)
def test_juego_racha_mostrada(cliente, repo, ultima, racha_mostrada):
    guardado = FilaJuego(racha=5 if ultima else 0, ultima_practica=ultima, xp_total=40, xp_semana=20)
    repo.juegos[SERVIDOR_USUARIO] = guardado
    estado = ok(cliente.get("/v1/juego"), "estado_juego")
    assert estado == {"racha": racha_mostrada, "xp_total": 40, "xp_semana": 20, "meta_diaria": 100, "xp_hoy": 0,
                      "liga": "bronce"}
    assert repo.juegos[SERVIDOR_USUARIO] == guardado and repo.confirmaciones == 0  # leer no escribe


def test_racha_vencida_vuelve_a_1_al_completar(cliente, repo):
    repo.juegos[SERVIDOR_USUARIO] = FilaJuego(racha=9, ultima_practica=ANTEAYER, xp_total=0, xp_semana=0)
    assert ok(cliente.get("/v1/yo"), "yo")["juego"]["racha"] == 0
    respuesta_id = responder(cliente, "caso-primero")["respuesta_id"]
    assert ok(autoevaluar(cliente, respuesta_id), "estado_juego")["racha"] == 1


def test_juego_sin_fila_en_juego(cliente, repo):
    del repo.juegos[SERVIDOR_USUARIO]
    assert ok(cliente.get("/v1/juego"), "estado_juego")["racha"] == 0
    respuesta_id = responder(cliente, "caso-primero")["respuesta_id"]
    assert ok(autoevaluar(cliente, respuesta_id), "estado_juego")["racha"] == 1
    assert repo.juegos[SERVIDOR_USUARIO] == FilaJuego(1, HOY, 0, 0)


def test_fecha_de_hoy_es_la_de_bogota(monkeypatch):
    from app.routers import practica

    monkeypatch.setattr(practica, "hoy_en_bogota", lambda: date(2030, 1, 2))
    assert practica.fecha_de_hoy() == date(2030, 1, 2)


# El repositorio falso y el real tienen la misma forma; las consultas compilan para Postgres ------


def _metodos(clase) -> dict[str, list[str]]:
    return {
        nombre: list(inspect.signature(f).parameters)
        for nombre, f in inspect.getmembers(clase, inspect.isfunction)
        if not nombre.startswith("_")
    }


def test_repositorio_falso_imita_al_real():
    assert _metodos(RepositorioFalso) == _metodos(RepositorioPractica)


class Resultado:
    def __init__(self, valor):
        self.valor = valor

    def scalar_one_or_none(self):
        return self.valor

    scalar_one = scalar_one_or_none

    def first(self):
        return self.valor

    def mappings(self):
        return self


class SesionQueAnota:
    """Compila cada sentencia para Postgres y devuelve lo que diga `respuestas` (por orden de llegada)."""

    def __init__(self, *respuestas):
        self.sql: list[str] = []
        self.parametros: list[dict] = []
        self.respuestas = list(respuestas)
        self.confirmada = False

    def execute(self, sentencia):
        compilada = sentencia.compile(dialect=postgresql.dialect())
        self.sql.append(re.sub(r"\s+", " ", str(compilada)))
        self.parametros.append(compilada.params)
        return Resultado(self.respuestas.pop(0) if self.respuestas else None)

    def commit(self):
        self.confirmada = True


def test_repositorio_real_consultas():
    sesion = SesionQueAnota(SERVIDOR_USUARIO, None, (3, AYER, 10, 5))
    repo = RepositorioPractica(sesion)
    assert repo.servidor_de(USUARIO.id, bloquear=True) == SERVIDOR_USUARIO
    assert "FROM perfiles WHERE perfiles.id = " in sesion.sql[-1] and sesion.sql[-1].endswith("FOR UPDATE")
    assert repo.caso_siguiente(SERVIDOR_USUARIO) is None
    assert "NULLS FIRST" in sesion.sql[-1] and "respuesta_modelo" not in sesion.sql[-1]
    assert "max(respuestas.creado)" in sesion.sql[-1] and "WHERE respuestas.servidor_id = " in sesion.sql[-1]
    assert repo.juego_de(SERVIDOR_USUARIO) == FilaJuego(3, AYER, 10, 5)
    assert "FOR UPDATE" not in sesion.sql[-1]


def test_repositorio_real_escrituras():
    sesion = SesionQueAnota()
    repo = RepositorioPractica(sesion)
    repo.guardar_racha(SERVIDOR_USUARIO, 2, HOY)
    assert "INSERT INTO juego" in sesion.sql[-1]
    conflicto = (
        "ON CONFLICT (servidor_id) DO UPDATE SET racha = excluded.racha, ultima_practica = excluded.ultima_practica"
    )
    assert conflicto in sesion.sql[-1]
    assert sesion.parametros[-1]["racha"] == 2 and sesion.parametros[-1]["ultima_practica"] == HOY
    repo.estado_respuesta(uuid.uuid4(), SERVIDOR_USUARIO)
    assert "respuestas.servidor_id = " in sesion.sql[-1] and sesion.sql[-1].endswith("FOR UPDATE")
    repo.guardar_autoevaluacion(uuid.uuid4(), AUTOEVALUACION)
    assert sesion.sql[-1].startswith("UPDATE respuestas SET autoevaluacion=")
    repo.crear_servidor(USUARIO.id, "Laura")
    servidor, juego, perfil = sesion.sql[-3:]
    assert servidor.startswith("INSERT INTO servidores") and servidor.endswith("RETURNING servidores.id")
    assert juego.startswith("INSERT INTO juego") and juego.endswith("ON CONFLICT DO NOTHING")
    assert perfil.startswith("UPDATE perfiles SET servidor_id=") and "WHERE perfiles.id = " in perfil
    assert sesion.parametros[-3]["alias"] == "Laura" and sesion.parametros[-1]["id_1"] == USUARIO.id
    assert not sesion.confirmada
    repo.confirmar()
    assert sesion.confirmada


def test_estado_respuesta_real():
    assert RepositorioPractica(SesionQueAnota(None)).estado_respuesta(uuid.uuid4(), SERVIDOR_USUARIO) == "no_existe"

    @dataclass
    class Fila:
        autoevaluacion: dict | None

    sesion = SesionQueAnota(Fila(None), Fila(AUTOEVALUACION))
    repo = RepositorioPractica(sesion)
    assert repo.estado_respuesta(uuid.uuid4(), SERVIDOR_USUARIO) == "pendiente"
    assert repo.estado_respuesta(uuid.uuid4(), SERVIDOR_USUARIO) == "evaluada"


# Migración 0004 (modo --sql, sin base) --------------------------------------------------------


def _alembic(*args: str) -> str:
    r = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", str(API / "alembic.ini"), *args],
        cwd=API,
        env={**os.environ, "DATABASE_URL": "postgresql://ficticio:ficticio@localhost:5432/ficticio"},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert r.returncode == 0, r.stderr
    return r.stdout


@pytest.fixture(scope="module")
def sql_0004() -> str:
    return _alembic("upgrade", "0003:0004", "--sql")


def test_0004_va_despues_de_0003_sin_ramas():
    from alembic.config import Config as ConfigAlembic
    from alembic.script import ScriptDirectory

    guion = ScriptDirectory.from_config(ConfigAlembic(str(API / "alembic.ini")))
    assert len(guion.get_heads()) == 1  # la cabeza la lleva la última migración (0005 en el sprint 3)
    assert guion.get_revision("0004").down_revision == "0003"


def test_0004_crea_rubricas_con_rls(sql_0004):
    assert "-- Running upgrade 0003 -> 0004" in sql_0004
    assert (
        "create table public.rubricas (\n"
        "  id text primary key,\n"
        "  criterios jsonb not null,\n"
        "  actualizado timestamptz not null default now()\n"
        ");"
    ) in sql_0004
    assert "alter table public.rubricas enable row level security;" in sql_0004
    assert "create policy" not in sql_0004.lower()
    assert "UPDATE alembic_version SET version_num='0004' WHERE alembic_version.version_num = '0003';" in sql_0004


def test_0004_en_la_cadena_completa():
    sql = _alembic("upgrade", "head", "--sql")
    assert sql.index("-- Running upgrade 0002 -> 0003") < sql.index("-- Running upgrade 0003 -> 0004")
    assert "alter table public.rubricas enable row level security;" in sql


def test_0004_bajada():
    sql = _alembic("downgrade", "0004:0003", "--sql")
    assert "drop table public.rubricas;" in sql
    assert "UPDATE alembic_version SET version_num='0003' WHERE alembic_version.version_num = '0004';" in sql

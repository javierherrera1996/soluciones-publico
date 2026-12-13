"""Banco de preguntas para el admin (HAC-24, SPEC §5.1, §7 y §14). Sin red ni Postgres: quien entra se reemplaza
con dependency_overrides y la base es SQLite en memoria con las tablas del SPEC §4 que se usan.

SQLite no tiene `jsonb`, `jsonb_typeof`, `jsonb_array_length`, `char_length` ni el operador `?` de jsonb: aquí se
definen o se traducen, para que las reglas de la tabla `preguntas` (opciones, correcta, fuentes, imagen y «aprobada
solo con la cita verificada») corran de verdad, como en Postgres. También se encienden las llaves foráneas.
`test_cargar_preguntas.py` y `test_preguntas_admin_integracion.py` usan esta base y estos datos.
"""

import json
import pathlib
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from sqlalchemy import Engine, create_engine, event, func, select
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from sqlalchemy.schema import CreateIndex, CreateTable

from app.auth import usuario_actual
from app.db import modelos as m
from app.db.sesion import obtener_sesion
from app.esquemas import Perfil
from app.main import app
from app.preguntas import datos
from app.preguntas.esquemas import PreguntaAdmin
from app.routers import preguntas_admin

CONTRATOS = pathlib.Path(__file__).resolve().parents[2] / "contratos"
_TODOS = [json.loads(r.read_text(encoding="utf-8")) for r in (CONTRATOS / "schemas").glob("*.schema.json")]
_REGISTRO = Registry().with_resources((s["$id"], Resource.from_contents(s)) for s in _TODOS)


def validar(nombre: str, datos_: Any) -> None:
    """Valida contra contratos/schemas/<nombre>.schema.json, con sus $ref y sus formatos."""
    esquema = json.loads((CONTRATOS / "schemas" / f"{nombre}.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator(esquema, registry=_REGISTRO, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(datos_)


def ejemplo(nombre: str) -> dict[str, Any]:
    return json.loads((CONTRATOS / "ejemplos" / f"{nombre}.json").read_text(encoding="utf-8"))


# Base en memoria -------------------------------------------------------------------------------------------------

TABLAS = [m.Entidad, m.Servidor, m.Perfil, m.Habilidad, m.Documento, m.Pregunta]
HABILIDADES = {  # las diez (migraciones 0002 y 0007); la dimensión sale de DIMENSION_DE_HABILIDAD
    "empatia": "Empatía",
    "lenguaje_claro": "Lenguaje claro",
    "manejo_conflicto": "Manejo de conflicto",
    "gestion_peticiones": "Gestión de peticiones",
    "protocolos_atencion": "Protocolos de atención",
    "atencion_diferencial": "Atención diferencial",
    "autocuidado": "Autocuidado",
    "orientacion_ciudadania": "Orientación a la ciudadanía",
    "trabajo_equipo": "Trabajo en equipo",
    "adaptacion_aprendizaje": "Adaptación al cambio y aprendizaje continuo",
}


@compiles(JSONB, "sqlite")
def _jsonb_en_sqlite(_tipo, _compilador, **_kw) -> str:
    return "JSON"


def _tipo_json(valor: str | None) -> str | None:
    if valor is None:
        return None
    dato = json.loads(valor)
    if isinstance(dato, bool):
        return "boolean"
    return {list: "array", dict: "object", str: "string", int: "number", float: "number", type(None): "null"}[type(dato)]


def _funciones_de_postgres(conexion, _registro) -> None:
    conexion.create_function("jsonb_typeof", 1, _tipo_json, deterministic=True)
    conexion.create_function("jsonb_array_length", 1, lambda v: len(json.loads(v)), deterministic=True)
    conexion.create_function("char_length", 1, len, deterministic=True)
    conexion.execute("pragma foreign_keys = on")


def _crear_preguntas(conexion) -> None:
    """`preguntas` con sus reglas. `imagen ? 'url'` (¿trae la llave?) se escribe con json_extract en SQLite."""
    ddl = str(CreateTable(m.Pregunta.__table__).compile(dialect=conexion.dialect))
    for llave in ("url", "alt"):
        ddl = ddl.replace(f"imagen ? '{llave}'", f"json_extract(imagen, '$.{llave}') is not null")
    assert "?" not in ddl, ddl
    conexion.exec_driver_sql(ddl)
    for indice in m.Pregunta.__table__.indexes:
        conexion.execute(CreateIndex(indice))


def motor_en_memoria() -> Engine:
    """SQLite en memoria con perfiles, habilidades, documentos y preguntas, y las 4 habilidades de la semilla."""
    motor = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    event.listen(motor, "connect", _funciones_de_postgres)
    m.Base.metadata.create_all(motor, tables=[t.__table__ for t in TABLAS if t is not m.Pregunta])
    with motor.begin() as conexion:
        _crear_preguntas(conexion)
    with Session(motor) as s:
        s.add_all(m.Habilidad(id=i, nombre=n, criterios=["empatia", "claridad", "solucion", "plazo"]) for i, n in HABILIDADES.items())
        s.commit()
    return motor


# Personas y datos ficticios ----------------------------------------------------------------------------------------

LAURA = Perfil(
    id=UUID("1f0c6c1e-7a52-4c1b-9d8e-2b6a1d3c4e5f"), correo="laura.gomez@ejemplo.test", nombre="Laura Gómez",
    rol="usuario", proveedor="google", es_demo=False, entidad=None,
)
MARTA = Perfil(
    id=UUID("6b8e2f4a-1c3d-4e5f-8a9b-0c1d2e3f4a5b"), correo="marta.ruiz@ejemplo.test", nombre="Marta Ruiz",
    rol="admin", proveedor="azure", es_demo=False, entidad=None,
)
ADMIN_DEMO = Perfil(
    id=UUID("0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d"), correo="admin.demo@ejemplo.test", nombre="Admin demo",
    rol="admin", proveedor="email", es_demo=True, entidad=None,
)

DOC_ID = UUID("4d5e6f70-8192-4a3b-9c4d-5e6f7a8b9c0d")
DOC_TEXTO = (
    "Circular de horarios de atención (dato de ejemplo).\n"
    "1. Los puntos de atención abren de lunes a viernes de 7:00 a. m. a 4:30 p. m. en jornada continua.\n"
    "2. Quien tome turno antes de la hora de cierre será atendido el mismo día."
)
CITA_BUENA = "Quien tome turno antes de la hora de cierre será atendido el mismo día."
CITA_INVENTADA = "La espera en los puntos de atención no supera los 30 minutos."


def fuente_doc(texto: str, documento_id: UUID | str = DOC_ID) -> dict[str, Any]:
    return {"tipo": "documento", "referencia": "Circular de ejemplo, punto 2", "texto": texto, "documento_id": str(documento_id)}


SEMILLA = ejemplo("pregunta_admin")  # alterado-p1: aprobada, semilla, fuentes del Manual
IA = ejemplo("pregunta_admin.ia")  # ia-7c1e9a2b: borrador de la IA con la cita en la circular
SIN_CITA = {**IA, "id": "ia-sin-cita", "enunciado": "¿Cuánto dura la espera?", "fuentes": [fuente_doc(CITA_INVENTADA)],
            "explicacion": "La circular dice que la espera no supera los 30 minutos.", "cita_verificada": False}
DESCARTADA = {**SEMILLA, "id": "manual-descartada", "origen": "manual", "estado": "descartada", "curso": None,
              "enunciado": "Pregunta repetida que un admin descartó."}

HACE_UN_RATO = datetime(2026, 12, 12, 15, 0)
ANTES = datetime(2026, 12, 12, 10, 0)


def _fila(p: dict[str, Any], cuando: datetime) -> m.Pregunta:
    columnas = {k: v for k, v in p.items() if k not in ("habilidad", "documento_id", "creada", "actualizada")}
    return m.Pregunta(
        **columnas,
        habilidad_id=p["habilidad"],
        documento_id=UUID(p["documento_id"]) if p["documento_id"] else None,
        creada=cuando,
        actualizada=cuando,
    )


def _sembrar(sesion: Session) -> None:
    for p in (LAURA, MARTA, ADMIN_DEMO):
        sesion.add(m.Perfil(**p.model_dump(exclude={"entidad"})))
    sesion.add(m.Documento(id=DOC_ID, titulo="Circular de horarios (ejemplo)", texto=DOC_TEXTO))
    sesion.flush()
    sesion.add_all([_fila(SEMILLA, ANTES), _fila(IA, HACE_UN_RATO), _fila(SIN_CITA, ANTES), _fila(DESCARTADA, ANTES)])
    sesion.commit()


@pytest.fixture
def motor() -> Engine:
    motor = motor_en_memoria()
    with Session(motor) as s:
        _sembrar(s)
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


def ok(r, estado: int = 200, schema: str = "pregunta_admin") -> dict:
    assert r.status_code == estado, r.text
    validar(schema, r.json())
    return r.json()


def leer(motor, id_: str) -> m.Pregunta | None:
    with Session(motor) as s:
        return s.get(m.Pregunta, id_)


def ids(r) -> list[str]:
    return [p["id"] for p in r.json()["preguntas"]]


CONTEO = {"todas": 4, "borrador": 2, "aprobada": 1, "descartada": 1}
NUEVA = ejemplo("nueva_pregunta")
RUTA = "/v1/admin/preguntas"


# Permisos ---------------------------------------------------------------------------------------------------------


def test_sin_token_401(cliente):
    error(cliente.get(RUTA), 401, "NO_AUTENTICADO")
    error(cliente.post(RUTA, json=NUEVA), 401, "NO_AUTENTICADO")
    error(cliente.patch(f"{RUTA}/ia-7c1e9a2b", json={"estado": "aprobada"}), 401, "NO_AUTENTICADO")


def test_usuario_no_entra_al_banco_403(cliente):
    como(LAURA)
    error(cliente.get(RUTA), 403, "SIN_PERMISO")
    error(cliente.post(RUTA, json=NUEVA), 403, "SIN_PERMISO")
    error(cliente.patch(f"{RUTA}/ia-7c1e9a2b", json={"estado": "aprobada"}), 403, "SIN_PERMISO")


def test_admin_demo_lee_el_banco(cliente):
    como(ADMIN_DEMO)
    r = cliente.get(RUTA)
    ok(r, schema="lista_preguntas_admin")
    assert r.json()["conteo"] == CONTEO


def test_admin_demo_no_crea_ni_cambia_403(cliente, motor):
    como(ADMIN_DEMO)
    cuerpo = error(cliente.post(RUTA, json=NUEVA), 403, "SIN_PERMISO")
    assert cuerpo["mensaje"] == "La cuenta demo solo puede mirar, no cambiar."
    for cambio in ({"estado": "aprobada"}, {"estado": "descartada"}, {"enunciado": "Otro"}):
        error(cliente.patch(f"{RUTA}/ia-7c1e9a2b", json=cambio), 403, "SIN_PERMISO")
    # Aunque mande algo inválido, primero se le dice que no puede.
    error(cliente.patch(f"{RUTA}/ia-7c1e9a2b", json={}), 403, "SIN_PERMISO")
    pregunta = leer(motor, "ia-7c1e9a2b")
    assert (pregunta.estado, pregunta.enunciado, pregunta.revisada_por) == ("borrador", IA["enunciado"], None)
    with Session(motor) as s:
        assert s.scalar(select(func.count()).select_from(m.Pregunta)) == 4


# GET /v1/admin/preguntas --------------------------------------------------------------------------------------------


def test_lista_borradores_primero_y_conteo(cliente):
    como(MARTA)
    r = cliente.get(RUTA)
    cuerpo = ok(r, schema="lista_preguntas_admin")
    # Borradores (el que cambió más reciente primero), aprobadas y descartadas.
    assert ids(r) == ["ia-7c1e9a2b", "ia-sin-cita", "alterado-p1", "manual-descartada"]
    assert cuerpo["conteo"] == CONTEO


def test_cada_pregunta_sale_como_el_contrato(cliente):
    como(MARTA)
    por_id = {p["id"]: p for p in cliente.get(RUTA).json()["preguntas"]}
    sin_fechas = lambda p: {k: v for k, v in p.items() if k not in ("creada", "actualizada")}  # noqa: E731
    # Sin imagen, la API dice imagen: null.
    assert sin_fechas(por_id["alterado-p1"]) == sin_fechas(SEMILLA) | {"imagen": None}
    assert sin_fechas(por_id["ia-7c1e9a2b"]) == sin_fechas(IA) | {"imagen": None}
    assert por_id["ia-sin-cita"]["cita_verificada"] is False
    # Fechas con zona, como pide el contrato.
    assert datetime.fromisoformat(por_id["alterado-p1"]["creada"]) == ANTES.replace(tzinfo=UTC)


@pytest.mark.parametrize(
    ("consulta", "esperados"),
    [
        ("estado=borrador", ["ia-7c1e9a2b", "ia-sin-cita"]),
        ("estado=aprobada", ["alterado-p1"]),
        ("estado=descartada", ["manual-descartada"]),
        ("origen=ia", ["ia-7c1e9a2b", "ia-sin-cita"]),
        ("origen=semilla", ["alterado-p1"]),
        ("origen=manual&estado=aprobada", []),
        ("q=GRITA", ["alterado-p1"]),  # en el enunciado, sin distinguir mayúsculas
        ("q=jornada%20continua", ["ia-7c1e9a2b"]),  # en la explicación
        ("q=sin-cita", ["ia-sin-cita"]),  # en el id
        ("q=curso-alterado", ["alterado-p1"]),  # en el curso
        ("q=gestion_peticiones", ["ia-7c1e9a2b", "ia-sin-cita"]),  # en la habilidad
        ("q=%20%20espera%20", ["ia-sin-cita"]),  # sin espacios alrededor
        ("q=ia&origen=ia&estado=borrador", ["ia-7c1e9a2b", "ia-sin-cita"]),
        ("q=%25", []),  # % es una letra, no un comodín
        ("q=nada-de-esto", []),
        ("q=", None),  # vacío: sin filtro
    ],
)
def test_filtros_y_conteo_sin_filtrar(cliente, consulta, esperados):
    como(MARTA)
    r = cliente.get(f"{RUTA}?{consulta}")
    ok(r, schema="lista_preguntas_admin")
    assert ids(r) == (esperados if esperados is not None else ids(cliente.get(RUTA)))
    assert r.json()["conteo"] == CONTEO


@pytest.mark.parametrize("consulta", ["estado=publicada", "origen=humano", "estado="])
def test_filtro_invalido_422(cliente, consulta):
    como(MARTA)
    error(cliente.get(f"{RUTA}?{consulta}"), 422, "VALIDACION")


def test_q_demasiado_largo_422(cliente):
    como(MARTA)
    error(cliente.get(RUTA, params={"q": "x" * 101}), 422, "VALIDACION")


def test_banco_vacio(cliente, motor):
    como(MARTA)
    with Session(motor) as s:
        for p in s.scalars(select(m.Pregunta)):
            s.delete(p)
        s.commit()
    r = cliente.get(RUTA)
    assert ok(r, schema="lista_preguntas_admin") == {
        "preguntas": [], "conteo": {"todas": 0, "borrador": 0, "aprobada": 0, "descartada": 0},
    }


# POST /v1/admin/preguntas -----------------------------------------------------------------------------------------


def test_admin_crea_una_pregunta_manual_aprobada(cliente, motor):
    como(MARTA)
    creada = ok(cliente.post(RUTA, json=NUEVA), 201)
    assert creada["id"].startswith("manual-")
    assert {k: creada[k] for k in NUEVA} == NUEVA
    assert (creada["origen"], creada["estado"], creada["cita_verificada"]) == ("manual", "aprobada", True)
    assert (creada["documento_id"], creada["dificultad_b"]) == (None, 0.0)
    fila = leer(motor, creada["id"])
    assert (fila.creada_por, fila.revisada_por, fila.habilidad_id) == (MARTA.id, MARTA.id, "manejo_conflicto")
    # Y la lista la cuenta.
    r = cliente.get(RUTA, params={"origen": "manual", "estado": "aprobada"})
    assert ids(r) == [creada["id"]]
    assert r.json()["conteo"] == {**CONTEO, "todas": 5, "aprobada": 2}


def test_crear_como_borrador_no_la_da_por_revisada(cliente, motor):
    como(MARTA)
    creada = ok(cliente.post(RUTA, json={**NUEVA, "estado": "borrador", "curso": None}), 201)
    assert (creada["estado"], creada["habilidad"], creada["curso"]) == ("borrador", "manejo_conflicto", None)
    assert leer(motor, creada["id"]).revisada_por is None


def test_crear_pide_la_habilidad_y_el_grupo_sale_de_ella(cliente, motor):
    """El grupo no se escribe a mano: es la dimensión de la habilidad (migración 0009, SPEC §4 «Dos ejes»)."""
    como(MARTA)
    sin_grupo = {k: v for k, v in NUEVA.items() if k != "grupo"}
    assert ok(cliente.post(RUTA, json={**sin_grupo, "habilidad": "trabajo_equipo"}), 201)["grupo"] == "estrategica"
    otro = ok(cliente.post(RUTA, json={**NUEVA, "grupo": "tecnica"}), 201)  # manejo_conflicto es socioemocional
    assert (otro["grupo"], leer(motor, otro["id"]).grupo) == ("socioemocional", "socioemocional")
    sin_habilidad = {k: v for k, v in NUEVA.items() if k != "habilidad"}
    error(cliente.post(RUTA, json=sin_habilidad), 422, "VALIDACION")
    error(cliente.post(RUTA, json={**NUEVA, "habilidad": None}), 422, "VALIDACION")


def test_dos_preguntas_nuevas_no_comparten_id(cliente):
    como(MARTA)
    assert ok(cliente.post(RUTA, json=NUEVA), 201)["id"] != ok(cliente.post(RUTA, json=NUEVA), 201)["id"]


def test_crear_citando_un_documento_verifica_la_cita(cliente):
    como(MARTA)
    # Mayúsculas, espacios y comillas distintos no importan (citas.py).
    cita = f"  «{CITA_BUENA.upper()}»  "
    creada = ok(cliente.post(RUTA, json={**NUEVA, "fuentes": [fuente_doc(cita)]}), 201)
    assert (creada["estado"], creada["cita_verificada"]) == ("aprobada", True)
    assert creada["fuentes"] == [fuente_doc(cita)]


@pytest.mark.parametrize("estado", [None, "aprobada"])
def test_no_nace_aprobada_si_la_cita_no_esta_en_el_documento(cliente, motor, estado):
    como(MARTA)
    cuerpo = {**NUEVA, "fuentes": [fuente_doc(CITA_INVENTADA)]} | ({"estado": estado} if estado else {})
    e = error(cliente.post(RUTA, json=cuerpo), 422, "VALIDACION")
    assert e["mensaje"] == preguntas_admin.SIN_CITA
    with Session(motor) as s:
        assert s.scalar(select(func.count()).select_from(m.Pregunta)) == 4


@pytest.mark.parametrize("documento_id", [DOC_ID, UUID("00000000-0000-4000-8000-000000000000")])
def test_en_borrador_queda_sin_cita(cliente, documento_id):
    como(MARTA)
    texto = CITA_INVENTADA if documento_id == DOC_ID else CITA_BUENA  # o el documento no existe
    cuerpo = {**NUEVA, "estado": "borrador", "fuentes": [NUEVA["fuentes"][0], fuente_doc(texto, documento_id)]}
    creada = ok(cliente.post(RUTA, json=cuerpo), 201)
    assert (creada["estado"], creada["cita_verificada"]) == ("borrador", False)


VF = ["Verdadero", "Falso"]


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"tipo": "verdadero_falso"}, "Una pregunta de verdadero o falso lleva dos opciones: «Verdadero» y «Falso»."),
        ({"opciones": ["a", "b", "c"]}, "Una pregunta de opción múltiple lleva 4 o 5 opciones."),
        ({"correcta": 4}, "La respuesta correcta tiene que ser una de las opciones."),
        ({"tipo": "verdadero_falso", "opciones": VF, "correcta": 2}, "La respuesta correcta tiene que ser una de las opciones."),
        ({"habilidad": "paciencia"}, "No existe la habilidad «paciencia»."),
        ({"opciones": ["a", "b", "c", "d", "e", "f"]}, None),
        ({"correcta": "1"}, None),
        ({"correcta": True}, None),
        ({"fuentes": []}, None),
        ({"fuentes": [{"tipo": "manual", "referencia": "Manual V3"}]}, None),  # sin la cita exacta
        ({"fuentes": [{"tipo": "documento", "referencia": "Doc", "texto": CITA_BUENA}]}, None),  # sin documento_id
        ({"fuentes": [{**NUEVA["fuentes"][0], "url": "http://inseguro.ejemplo.test"}]}, None),
        ({"grupo": "otro"}, None),
        ({"habilidad": "Empatía"}, None),
        ({"curso": "Curso Alterado"}, None),
        ({"dificultad_b": 3.5}, None),
        ({"estado": "descartada"}, None),
        ({"enunciado": ""}, None),
        ({"origen": "semilla"}, None),  # lo pone la API
        ({"cita_verificada": True}, None),  # la calcula la API
        ({"id": "mi-pregunta"}, None),
    ],
)
def test_entrada_invalida_422(cliente, motor, cambios, mensaje):
    como(MARTA)
    e = error(cliente.post(RUTA, json={**NUEVA, **cambios}), 422, "VALIDACION")
    if mensaje:
        assert e["mensaje"] == mensaje
    with Session(motor) as s:
        assert s.scalar(select(func.count()).select_from(m.Pregunta)) == 4


def test_verdadero_falso_y_cinco_opciones_si_entran(cliente):
    como(MARTA)
    vf = ok(cliente.post(RUTA, json={**NUEVA, "tipo": "verdadero_falso", "opciones": VF, "correcta": 0}), 201)
    assert vf["opciones"] == VF
    cinco = ok(cliente.post(RUTA, json={**NUEVA, "opciones": ["a", "b", "c", "d", "e"], "correcta": 4, "dificultad_b": -1}), 201)
    assert (cinco["correcta"], cinco["dificultad_b"]) == (4, -1.0)


# PATCH /v1/admin/preguntas/{id} -----------------------------------------------------------------------------------


def test_aprobar_un_borrador_con_la_cita_verificada(cliente, motor):
    como(MARTA)
    aprobada = ok(cliente.patch(f"{RUTA}/ia-7c1e9a2b", json=ejemplo("cambio_pregunta")))
    assert (aprobada["estado"], aprobada["cita_verificada"]) == ("aprobada", True)
    assert datetime.fromisoformat(aprobada["actualizada"]) > HACE_UN_RATO.replace(tzinfo=UTC)
    assert datetime.fromisoformat(aprobada["creada"]) == HACE_UN_RATO.replace(tzinfo=UTC)  # no cambia
    fila = leer(motor, "ia-7c1e9a2b")
    assert (fila.estado, fila.revisada_por) == ("aprobada", MARTA.id)
    assert cliente.get(RUTA).json()["conteo"] == {**CONTEO, "borrador": 1, "aprobada": 2}


def test_aprobar_sin_la_cita_verificada_422(cliente, motor):
    como(MARTA)
    e = error(cliente.patch(f"{RUTA}/ia-sin-cita", json={"estado": "aprobada"}), 422, "VALIDACION")
    assert e["mensaje"] == preguntas_admin.SIN_CITA
    fila = leer(motor, "ia-sin-cita")
    assert (fila.estado, fila.cita_verificada, fila.revisada_por) == ("borrador", False, None)


def test_corregir_la_cita_y_aprobar_en_el_mismo_cambio(cliente, motor):
    como(MARTA)
    r = cliente.patch(f"{RUTA}/ia-sin-cita", json={"fuentes": [fuente_doc(CITA_BUENA)], "estado": "aprobada"})
    assert (ok(r)["estado"], r.json()["cita_verificada"]) == ("aprobada", True)


def test_corregir_la_cita_la_deja_verificada_y_luego_se_aprueba(cliente):
    como(MARTA)
    corregida = ok(cliente.patch(f"{RUTA}/ia-sin-cita", json={"fuentes": [fuente_doc(CITA_BUENA)]}))
    assert (corregida["estado"], corregida["cita_verificada"]) == ("borrador", True)
    assert ok(cliente.patch(f"{RUTA}/ia-sin-cita", json={"estado": "aprobada"}))["estado"] == "aprobada"


def test_descartar_y_recuperar(cliente, motor):
    como(MARTA)
    assert ok(cliente.patch(f"{RUTA}/alterado-p1", json={"estado": "descartada"}))["estado"] == "descartada"
    assert leer(motor, "alterado-p1").revisada_por == MARTA.id
    # Una sin cita se puede descartar o volver a borrador, pero no aprobar.
    assert ok(cliente.patch(f"{RUTA}/ia-sin-cita", json={"estado": "descartada"}))["estado"] == "descartada"
    assert ok(cliente.patch(f"{RUTA}/ia-sin-cita", json={"estado": "borrador"}))["estado"] == "borrador"
    assert ok(cliente.patch(f"{RUTA}/manual-descartada", json={"estado": "aprobada"}))["estado"] == "aprobada"


def test_editar_recalcula_la_cita_y_guarda_quien_y_cuando(cliente, motor):
    como(MARTA)
    editada = ok(cliente.patch(f"{RUTA}/ia-7c1e9a2b", json=ejemplo("cambio_pregunta.edicion")))
    assert {k: editada[k] for k in ("enunciado", "explicacion", "habilidad")} == ejemplo("cambio_pregunta.edicion")
    # Lo que no llegó queda igual.
    assert {k: editada[k] for k in ("tipo", "opciones", "correcta", "fuentes", "estado", "curso", "grupo")} == {
        k: IA[k] for k in ("tipo", "opciones", "correcta", "fuentes", "estado", "curso", "grupo")
    }
    assert editada["cita_verificada"] is True
    fila = leer(motor, "ia-7c1e9a2b")
    assert fila.revisada_por == MARTA.id
    assert fila.actualizada > HACE_UN_RATO
    # Cambiar la cita por una que no está en el documento la deja «sin cita».
    sin_cita = ok(cliente.patch(f"{RUTA}/ia-7c1e9a2b", json={"fuentes": [fuente_doc(CITA_INVENTADA)]}))
    assert (sin_cita["estado"], sin_cita["cita_verificada"]) == ("borrador", False)


def test_editar_una_aprobada_sin_dejarla_sin_cita(cliente, motor):
    como(MARTA)
    assert ok(cliente.patch(f"{RUTA}/ia-7c1e9a2b", json={"estado": "aprobada"}))["estado"] == "aprobada"
    e = error(cliente.patch(f"{RUTA}/ia-7c1e9a2b", json={"fuentes": [fuente_doc(CITA_INVENTADA)]}), 422, "VALIDACION")
    assert e["mensaje"] == preguntas_admin.SIN_CITA
    assert leer(motor, "ia-7c1e9a2b").fuentes == IA["fuentes"]
    # Si a la vez vuelve a borrador, sí se puede.
    r = cliente.patch(f"{RUTA}/ia-7c1e9a2b", json={"fuentes": [fuente_doc(CITA_INVENTADA)], "estado": "borrador"})
    assert (ok(r)["estado"], r.json()["cita_verificada"]) == ("borrador", False)


def test_editar_opciones_y_tipo(cliente):
    como(MARTA)
    vf = ok(cliente.patch(f"{RUTA}/alterado-p1", json={"tipo": "verdadero_falso", "opciones": VF, "correcta": 0}))
    assert (vf["tipo"], vf["opciones"], vf["correcta"]) == ("verdadero_falso", VF, 0)
    cinco = ok(cliente.patch(f"{RUTA}/ia-7c1e9a2b", json={"tipo": "opcion_multiple", "opciones": list("abcde"), "correcta": 4}))
    assert cinco["opciones"] == list("abcde")


@pytest.mark.parametrize(
    ("ruta", "cambio", "mensaje"),
    [
        # Se revisa la pregunta como quedaría: tipo, opciones y correcta guardadas más las que llegan.
        ("alterado-p1", {"tipo": "verdadero_falso"}, "Una pregunta de verdadero o falso lleva dos opciones: «Verdadero» y «Falso»."),
        ("ia-7c1e9a2b", {"tipo": "opcion_multiple"}, "Una pregunta de opción múltiple lleva 4 o 5 opciones."),
        ("alterado-p1", {"opciones": VF}, "Una pregunta de opción múltiple lleva 4 o 5 opciones."),
        ("ia-7c1e9a2b", {"correcta": 2}, "La respuesta correcta tiene que ser una de las opciones."),
        ("alterado-p1", {"opciones": ["a", "b", "c", "d", "e"], "correcta": 5}, None),
        ("alterado-p1", {"habilidad": "paciencia"}, "No existe la habilidad «paciencia»."),
        ("alterado-p1", {}, None),
        ("alterado-p1", {"enunciado": None}, None),
        ("alterado-p1", {"estado": None}, None),
        ("alterado-p1", {"cita_verificada": True}, None),
        ("alterado-p1", {"origen": "manual"}, None),
        ("alterado-p1", {"documento_id": str(DOC_ID)}, None),
        ("alterado-p1", {"fuentes": []}, None),
    ],
)
def test_cambio_invalido_422(cliente, motor, ruta, cambio, mensaje):
    como(MARTA)
    antes = datos.pregunta_admin(leer(motor, ruta))
    e = error(cliente.patch(f"{RUTA}/{ruta}", json=cambio), 422, "VALIDACION")
    if mensaje:
        assert e["mensaje"] == mensaje
    assert datos.pregunta_admin(leer(motor, ruta)) == antes


def test_pregunta_inexistente_404(cliente):
    como(MARTA)
    e = error(cliente.patch(f"{RUTA}/no-existe", json={"estado": "aprobada"}), 404, "NO_ENCONTRADO")
    assert e["mensaje"] == "No encontramos esa pregunta."


def test_quitar_habilidad_y_curso_con_null(cliente):
    """Un borrador puede quedar sin habilidad; una aprobada no (VALIDACION con un mensaje claro)."""
    como(MARTA)
    r = ok(cliente.patch(f"{RUTA}/ia-sin-cita", json={"habilidad": None, "curso": None}))
    assert (r["habilidad"], r["curso"], r["estado"]) == (None, None, "borrador")
    e = error(cliente.patch(f"{RUTA}/alterado-p1", json={"habilidad": None}), 422, "VALIDACION")
    assert e["mensaje"] == "Elige la habilidad que entrena la pregunta antes de aprobarla."
    r = ok(cliente.patch(f"{RUTA}/alterado-p1", json={"curso": None}))
    assert (r["habilidad"], r["curso"]) == ("manejo_conflicto", None)
    r = ok(cliente.patch(f"{RUTA}/alterado-p1", json={"habilidad": "empatia", "curso": "curso-pap", "dificultad_b": 1.5}))
    assert (r["habilidad"], r["curso"], r["dificultad_b"]) == ("empatia", "curso-pap", 1.5)


def test_aprobar_un_borrador_sin_habilidad_pide_elegirla(cliente):
    como(MARTA)
    ok(cliente.patch(f"{RUTA}/ia-7c1e9a2b", json={"habilidad": None}))
    e = error(cliente.patch(f"{RUTA}/ia-7c1e9a2b", json={"estado": "aprobada"}), 422, "VALIDACION")
    assert e["mensaje"] == "Elige la habilidad que entrena la pregunta antes de aprobarla."
    r = ok(cliente.patch(f"{RUTA}/ia-7c1e9a2b", json={"estado": "aprobada", "habilidad": "trabajo_equipo"}))
    assert (r["estado"], r["habilidad"], r["grupo"]) == ("aprobada", "trabajo_equipo", "estrategica")


def test_cambiar_la_habilidad_cambia_el_grupo(cliente, motor):
    como(MARTA)
    r = ok(cliente.patch(f"{RUTA}/alterado-p1", json={"habilidad": "lenguaje_claro"}))
    assert (r["habilidad"], r["grupo"], leer(motor, "alterado-p1").grupo) == ("lenguaje_claro", "tecnica", "tecnica")
    r = ok(cliente.patch(f"{RUTA}/alterado-p1", json={"grupo": "estrategica"}))  # con habilidad, manda ella
    assert r["grupo"] == "tecnica"


# Imagen (contratos/schemas/imagen.schema.json, migración 0006) -----------------------------------------------------

IMAGEN = ejemplo("imagen")


def test_crear_con_imagen_la_guarda_y_la_devuelve(cliente, motor):
    como(MARTA)
    creada = ok(cliente.post(RUTA, json={**NUEVA, "imagen": IMAGEN}), 201)
    assert creada["imagen"] == IMAGEN
    assert leer(motor, creada["id"]).imagen == IMAGEN
    sin_credito = {k: v for k, v in IMAGEN.items() if k != "credito"}
    assert ok(cliente.post(RUTA, json={**NUEVA, "imagen": {**sin_credito, "credito": None}}), 201)["imagen"] == sin_credito
    assert ok(cliente.post(RUTA, json={**NUEVA, "imagen": None}), 201)["imagen"] is None


def test_poner_y_quitar_la_imagen(cliente, motor):
    como(MARTA)
    assert ok(cliente.patch(f"{RUTA}/alterado-p1", json={"imagen": IMAGEN}))["imagen"] == IMAGEN
    # Cambiar otra cosa no la toca.
    assert ok(cliente.patch(f"{RUTA}/alterado-p1", json={"curso": None}))["imagen"] == IMAGEN
    assert ok(cliente.patch(f"{RUTA}/alterado-p1", json={"imagen": None}))["imagen"] is None
    with Session(motor) as s:  # NULL de SQL, no el null de JSON
        assert s.scalar(select(func.count()).select_from(m.Pregunta).where(m.Pregunta.imagen.is_(None))) == 4


@pytest.mark.parametrize(
    "imagen",
    [
        {**IMAGEN, "url": "http://inseguro.ejemplo.test/a.webp"},
        {**IMAGEN, "url": "imagenes/a.webp"},
        {"url": IMAGEN["url"]},  # sin texto alternativo
        {**IMAGEN, "alt": ""},
        {**IMAGEN, "ancho": 300},
        "/preguntas/a.webp",
    ],
)
def test_imagen_invalida_422(cliente, motor, imagen):
    como(MARTA)
    error(cliente.post(RUTA, json={**NUEVA, "imagen": imagen}), 422, "VALIDACION")
    error(cliente.patch(f"{RUTA}/alterado-p1", json={"imagen": imagen}), 422, "VALIDACION")
    assert leer(motor, "alterado-p1").imagen is None


def test_la_base_pide_url_y_alt_en_la_imagen(motor):
    with Session(motor) as s, pytest.raises(IntegrityError, match="preguntas_imagen_check"):
        s.add(_fila({**SEMILLA, "id": "a-la-fuerza", "imagen": {"url": IMAGEN["url"]}}, ANTES))
        s.commit()


# La base también lo impide ----------------------------------------------------------------------------------------


def test_la_base_no_deja_aprobar_sin_cita(motor):
    with Session(motor) as s, pytest.raises(IntegrityError, match="preguntas_aprobada_con_cita_check"):
        s.add(_fila({**SIN_CITA, "id": "a-la-fuerza", "estado": "aprobada"}, ANTES))
        s.commit()


@pytest.mark.parametrize(
    ("cambios", "regla"),
    [
        ({"tipo": "verdadero_falso"}, "preguntas_opciones_check"),
        ({"correcta": 4}, "preguntas_correcta_check"),
        ({"fuentes": []}, "preguntas_fuentes_check"),
    ],
)
def test_la_base_revisa_opciones_correcta_y_fuentes(motor, cambios, regla):
    with Session(motor) as s, pytest.raises(IntegrityError, match=regla):
        s.add(_fila({**SEMILLA, "id": "a-la-fuerza", **cambios}, ANTES))
        s.commit()


def test_si_la_base_rechaza_el_cambio_la_api_responde_validacion(cliente, motor, monkeypatch):
    """Red de seguridad: si una regla se escapa de la API, la base la para y nada se guarda."""
    como(MARTA)
    monkeypatch.setattr(preguntas_admin, "revisar_opciones", lambda *_: None)
    monkeypatch.setattr(datos, "cita_verificada", lambda *_: True)
    e = error(cliente.patch(f"{RUTA}/alterado-p1", json={"tipo": "verdadero_falso"}), 422, "VALIDACION")
    assert e["mensaje"] == preguntas_admin.NO_CUMPLE
    assert leer(motor, "alterado-p1").tipo == "opcion_multiple"


# Acceso a datos ----------------------------------------------------------------------------------------------------


def test_consultas_en_postgres():
    """Forma del SQL en el dialecto de Supabase: orden por estado, búsqueda con LIKE escapado y bloqueo."""
    compilada = datos.consulta_lista("borrador", "ia", "50%").compile(dialect=postgresql.dialect())
    sql = str(compilada)
    assert "ORDER BY CASE preguntas.estado WHEN" in sql
    assert "preguntas.actualizada DESC, preguntas.id" in sql
    assert "preguntas.enunciado ILIKE '%%' || %(enunciado_1)s::VARCHAR || '%%' ESCAPE '/'" in sql
    assert "preguntas.habilidad_id ILIKE" in sql
    assert compilada.params["enunciado_1"] == "50/%"
    assert "preguntas.estado = %(estado_1)s" in sql and "preguntas.origen = %(origen_1)s" in sql

    class Capturar:
        def scalars(self, consulta):
            self.sql = str(consulta.compile(dialect=postgresql.dialect()))
            return self

        def first(self):
            return None

    capturar = Capturar()
    assert datos.leer_para_cambio(capturar, "alterado-p1") is None
    assert capturar.sql.endswith("FOR UPDATE")


def test_buscador_de_documentos_lee_cada_uno_una_vez(motor):
    with Session(motor) as s:
        leidas: list[str] = []
        event.listen(s.get_bind(), "before_cursor_execute", lambda *a: leidas.append(a[2]))
        buscar = datos.buscador_de_documentos(s)
        assert buscar(str(DOC_ID)) == DOC_TEXTO
        assert buscar(str(DOC_ID)) == DOC_TEXTO
        assert buscar("00000000-0000-4000-8000-000000000000") is None
        assert buscar("no-es-uuid") is None
        assert len([q for q in leidas if "documentos" in q]) == 2


def test_fecha_sin_zona_se_entiende_en_utc():
    sin_zona = {**SEMILLA, "creada": "2026-12-12T15:00:00", "actualizada": "2026-12-12T15:00:00"}
    pregunta = PreguntaAdmin.model_validate(sin_zona)
    assert pregunta.creada.tzinfo is UTC
    validar("pregunta_admin", pregunta.model_dump(mode="json"))

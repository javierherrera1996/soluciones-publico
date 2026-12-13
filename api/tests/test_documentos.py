"""/v1/admin/documentos (HAC-27, SPEC §5.1, §7 y §14): subir un documento y generar preguntas con la IA.

Sin red ni Postgres. Quien entra se reemplaza con dependency_overrides y la IA es `ClienteFalso`: nunca se llama
a Claude de verdad. La base es SQLite en memoria con las tablas reales del SPEC §4 (JSONB se guarda como JSON) y
con sus CHECK de Postgres: char_length, jsonb_typeof y jsonb_array_length se registran como funciones de SQLite,
así una fila que Postgres rechazaría también falla aquí. Los documentos son ficticios.
"""

import json
import re
from uuid import UUID

import anthropic
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import CheckConstraint, MetaData, Table, create_engine, event, func, select, text
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from test_creador_preguntas import (
    CITA_ALTERADO,
    CITA_HORARIO,
    OM_ALTERADO,
    OM_INVENTADA,
    TEXTO,
    TITULO,
    VF_HORARIO,
    ClienteFalso,
    errores_contrato,
    respuesta,
)

from app.agentes import creador_preguntas as creador
from app.agentes.creador_preguntas import ConfigCreador, config_creador
from app.agentes.repositorio_documentos import RepositorioDocumentos, nuevo_id_pregunta
from app.auth import usuario_actual
from app.config import Config, config
from app.db import modelos as m
from app.db.sesion import obtener_sesion
from app.esquemas import Perfil
from app.main import app
from app.routers import documentos as ruta

MARTA = Perfil(
    id=UUID("6b8e2f4a-1c3d-4e5f-8a9b-0c1d2e3f4a5b"), correo="marta.ruiz@ejemplo.test", nombre="Marta Ruiz",
    rol="admin", proveedor="azure", es_demo=False, entidad=None,
)
ADMIN_DEMO = Perfil(
    id=UUID("0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d"), correo="admin.demo@ejemplo.test", nombre="Admin demo",
    rol="admin", proveedor="email", es_demo=True, entidad=None,
)
LAURA = Perfil(
    id=UUID("1f0c6c1e-7a52-4c1b-9d8e-2b6a1d3c4e5f"), correo="laura.gomez@ejemplo.test", nombre="Laura Gómez",
    rol="usuario", proveedor="google", es_demo=False, entidad=None,
)
HABILIDADES = {
    "empatia": "Empatía",
    "gestion_peticiones": "Gestión de peticiones",
    "lenguaje_claro": "Lenguaje claro",
    "manejo_conflicto": "Manejo de conflicto",
}
NO_EXISTE = UUID("9d9d9d9d-0000-4000-8000-000000000000")
CFG = ConfigCreador(_env_file=None)
BASE = "/v1/admin/documentos"


@compiles(JSONB, "sqlite")
def _jsonb_en_sqlite(_tipo, _compilador, **_):
    return "JSON"


def _funciones_de_postgres(conexion, _registro) -> None:
    """Lo que usan los CHECK de documentos y preguntas, para que SQLite los revise igual que Postgres."""

    def tipo_json(valor):
        dato = json.loads(valor)
        return "array" if isinstance(dato, list) else "object" if isinstance(dato, dict) else "otro"

    conexion.create_function("char_length", 1, len)
    conexion.create_function("jsonb_typeof", 1, tipo_json)
    conexion.create_function("jsonb_array_length", 1, lambda valor: len(json.loads(valor)))
    conexion.create_function("jsonb_tiene", 2, lambda valor, llave: llave in json.loads(valor))


def _tablas_para_sqlite() -> list[Table]:
    """Copia las tablas del SPEC §4 que se usan aquí. El operador `?` de jsonb («imagen ? 'url'») no existe en
    SQLite: en la copia, ese CHECK usa la función jsonb_tiene, que hace lo mismo."""
    copia = MetaData()
    modelos = (m.Entidad, m.Servidor, m.Perfil, m.Habilidad, m.Documento, m.Pregunta)
    tablas = [modelo.__table__.to_metadata(copia) for modelo in modelos]
    for tabla in tablas:
        for restriccion in [r for r in tabla.constraints if isinstance(r, CheckConstraint)]:
            sql = str(restriccion.sqltext)
            if " ? " in sql:
                tabla.constraints.remove(restriccion)
                nuevo = re.sub(r"(\w+) \? '(\w+)'", r"jsonb_tiene(\1, '\2')", sql)
                tabla.append_constraint(CheckConstraint(text(nuevo), name=restriccion.name))
    return tablas


@pytest.fixture
def motor():
    motor = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    event.listen(motor, "connect", _funciones_de_postgres)
    tablas = _tablas_para_sqlite()
    tablas[0].metadata.create_all(motor, tables=tablas)
    with Session(motor) as sesion:
        for p in (MARTA, ADMIN_DEMO, LAURA):
            sesion.add(m.Perfil(**p.model_dump(exclude={"entidad"})))
        sesion.add_all(m.Habilidad(id=i, nombre=n, criterios=["Criterio de ejemplo."]) for i, n in HABILIDADES.items())
        sesion.commit()
    return motor


class Contexto:
    def __init__(self, motor):
        self.motor = motor
        self.ia = ClienteFalso()
        self.cliente = TestClient(app)

    def como(self, perfil: Perfil) -> None:
        app.dependency_overrides[usuario_actual] = lambda: perfil

    def responde(self, *respuestas, al_llamar=None) -> ClienteFalso:
        self.ia = ClienteFalso(*respuestas, al_llamar=al_llamar)
        return self.ia

    def sin_ia(self) -> None:
        app.dependency_overrides[ruta.cliente_ia] = lambda: None

    def sesion(self) -> Session:
        return Session(self.motor)

    def preguntas(self) -> list[m.Pregunta]:
        with self.sesion() as s:
            return list(s.scalars(select(m.Pregunta).order_by(m.Pregunta.creada, m.Pregunta.enunciado)))

    def subir(self, titulo: str = TITULO, texto: str = TEXTO) -> dict:
        r = self.cliente.post(BASE, json={"titulo": titulo, "texto": texto})
        assert r.status_code == 201, r.text
        return r.json()

    def generar(self, id_) -> dict:
        r = self.cliente.post(f"{BASE}/{id_}/generar")
        assert r.status_code == 200, r.text
        documento = r.json()
        assert not errores_contrato("documento", documento), documento
        return documento


@pytest.fixture
def ctx(motor):
    def sesion_prueba():
        with Session(motor) as sesion:
            yield sesion

    contexto = Contexto(motor)
    app.dependency_overrides[obtener_sesion] = sesion_prueba
    app.dependency_overrides[config_creador] = lambda: CFG
    app.dependency_overrides[ruta.cliente_ia] = lambda: contexto.ia
    contexto.como(MARTA)
    yield contexto
    app.dependency_overrides.clear()


def error(r, estado: int, codigo: str) -> dict:
    assert r.status_code == estado, r.text
    assert not errores_contrato("error", r.json())
    assert r.json()["error"]["codigo"] == codigo
    return r.json()["error"]


def como_pregunta_admin(p: m.Pregunta) -> dict:
    """La fila como la mostraría GET /v1/admin/preguntas, para revisarla contra el contrato pregunta_admin."""
    return {
        "id": p.id, "tipo": p.tipo, "enunciado": p.enunciado, "opciones": p.opciones, "habilidad": p.habilidad_id,
        "curso": p.curso, "correcta": p.correcta, "explicacion": p.explicacion, "fuentes": p.fuentes,
        "estado": p.estado, "origen": p.origen, "grupo": p.grupo,
        "documento_id": str(p.documento_id) if p.documento_id else None, "cita_verificada": p.cita_verificada,
        "creada": "2026-12-12T15:00:00Z", "actualizada": "2026-12-12T15:00:00Z", "dificultad_b": p.dificultad_b,
        "imagen": p.imagen,
    }


# Permisos -----------------------------------------------------------------------------------------


def test_sin_token_401(ctx):
    app.dependency_overrides.pop(usuario_actual)
    error(ctx.cliente.get(BASE), 401, "NO_AUTENTICADO")
    error(ctx.cliente.post(BASE, json={"titulo": "x", "texto": "y"}), 401, "NO_AUTENTICADO")
    error(ctx.cliente.post(f"{BASE}/{NO_EXISTE}/generar"), 401, "NO_AUTENTICADO")


def test_un_usuario_no_entra_403(ctx):
    ctx.como(LAURA)
    error(ctx.cliente.get(BASE), 403, "SIN_PERMISO")
    error(ctx.cliente.post(BASE, json={"titulo": "Título", "texto": "Texto"}), 403, "SIN_PERMISO")
    error(ctx.cliente.post(f"{BASE}/{NO_EXISTE}/generar"), 403, "SIN_PERMISO")


def test_la_cuenta_demo_mira_pero_no_sube_ni_genera(ctx):
    documento = ctx.subir()
    ctx.como(ADMIN_DEMO)
    r = ctx.cliente.get(BASE)
    assert r.status_code == 200 and [d["id"] for d in r.json()["documentos"]] == [documento["id"]]

    e = error(ctx.cliente.post(BASE, json={"titulo": "Otro", "texto": "Texto de ejemplo."}), 403, "SIN_PERMISO")
    assert e["mensaje"] == "La cuenta demo solo puede mirar, no cambiar."
    error(ctx.cliente.post(f"{BASE}/{documento['id']}/generar"), 403, "SIN_PERMISO")
    assert ctx.ia.llamadas == [] and ctx.preguntas() == []


def test_la_cuenta_demo_tampoco_genera_aunque_falte_la_llave(ctx):
    ctx.sin_ia()
    documento = ctx.subir()
    ctx.como(ADMIN_DEMO)
    error(ctx.cliente.post(f"{BASE}/{documento['id']}/generar"), 403, "SIN_PERMISO")


# Subir y listar -----------------------------------------------------------------------------------


def test_subir_devuelve_el_documento_sin_texto_y_lo_guarda(ctx):
    documento = ctx.subir(f"  {TITULO} ", f"\n{TEXTO}\n\n")
    assert not errores_contrato("documento", documento), documento
    assert (documento["titulo"], documento["estado"], documento["preguntas_generadas"], documento["error"]) == (
        TITULO, "listo", 0, None,
    )
    assert "texto" not in documento
    with ctx.sesion() as s:
        guardado = s.get(m.Documento, UUID(documento["id"]))
        assert (guardado.texto, guardado.subido_por) == (TEXTO, MARTA.id)


def test_lista_vacia_y_del_mas_reciente_al_mas_viejo(ctx):
    r = ctx.cliente.get(BASE)
    assert r.status_code == 200 and r.json() == {"documentos": []}

    primero = ctx.subir("Primero de ejemplo")
    segundo = ctx.subir("Segundo de ejemplo")
    with ctx.sesion() as s:  # SQLite guarda el segundo con la misma marca de tiempo: se separan a mano
        viejo, nuevo = s.get(m.Documento, UUID(primero["id"])), s.get(m.Documento, UUID(segundo["id"]))
        viejo.creado = nuevo.creado.replace(year=2025)
        s.commit()
    lista = ctx.cliente.get(BASE).json()
    assert not errores_contrato("lista_documentos", lista), lista
    assert [d["titulo"] for d in lista["documentos"]] == ["Segundo de ejemplo", "Primero de ejemplo"]
    assert all("texto" not in d for d in lista["documentos"])


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"titulo": "", "texto": "Texto de ejemplo."},
        {"titulo": "   ", "texto": "Texto de ejemplo."},
        {"titulo": "Título", "texto": " \n "},
        {"titulo": "x" * 201, "texto": "Texto de ejemplo."},
        {"titulo": "Título", "texto": "x" * 200_001},
        {"titulo": "Título"},
        {"titulo": "Título", "texto": "Texto de ejemplo.", "estado": "listo"},
        {"titulo": 3, "texto": "Texto de ejemplo."},
    ],
)
def test_subir_valida_el_cuerpo(ctx, cuerpo):
    error(ctx.cliente.post(BASE, json=cuerpo), 422, "VALIDACION")
    assert ctx.cliente.get(BASE).json() == {"documentos": []}


@pytest.mark.parametrize(
    ("titulo", "texto", "clase"),
    [
        (TITULO, TEXTO + "\nDudas: escriba a laura.gomez@ejemplo.test.", "un correo"),
        ("Atención de laura.gomez@ejemplo.test", TEXTO, "un correo"),
        (TITULO, TEXTO + "\nLa ciudadana dejó su celular 310 555 0101.", "un teléfono"),
        (TITULO, TEXTO + "\nLínea fija: (601) 555-0101.", "un teléfono"),
        (TITULO, TEXTO + "\nLa señora, con cédula 52.123.456, pidió turno.", "un número de cédula"),
        (TITULO, TEXTO + "\nPeticionario: C.C. 1020304050.", "un número de cédula"),
        (TITULO, TEXTO + "\nRadicó con el número 80123456 ayer.", "un número de cédula"),
    ],
)
def test_subir_rechaza_datos_personales(ctx, titulo, texto, clase):
    e = error(ctx.cliente.post(BASE, json={"titulo": titulo, "texto": texto}), 422, "VALIDACION")
    assert clase in e["mensaje"]
    assert "No subas documentos con datos personales" in e["mensaje"]
    assert "laura.gomez@ejemplo.test" not in e["mensaje"] and "0101" not in e["mensaje"]
    assert ctx.cliente.get(BASE).json() == {"documentos": []}


@pytest.mark.parametrize(
    "texto",
    [
        "Línea 195 y línea 123. Horario de 7:00 a. m. a 4:30 p. m.",
        "La multa es de $ 1.300.000 o de 1.300.000 pesos.",
        "NIT 899.999.061-9. Ley 1755 de 2015 y Decreto 1166 de 2016.",
        "El 12/12/2026 se atendieron 5.773 personas en 116 puntos.",
        "Radicado 20261234567890 del sistema de ejemplo.",
    ],
)
def test_subir_acepta_numeros_que_no_son_de_personas(ctx, texto):
    ctx.subir(texto=f"{TEXTO}\n{texto}")


# Generar ------------------------------------------------------------------------------------------


def test_sin_anthropic_api_key_no_disponible(ctx):
    app.dependency_overrides.pop(ruta.cliente_ia)  # la dependencia de verdad, con la llave vacía
    app.dependency_overrides[config] = lambda: Config(_env_file=None, anthropic_api_key="  ")
    documento = ctx.subir()
    e = error(ctx.cliente.post(f"{BASE}/{documento['id']}/generar"), 503, "NO_DISPONIBLE")
    assert e["reintentable"] is True
    lista = ctx.cliente.get(BASE).json()["documentos"]
    assert (lista[0]["estado"], lista[0]["error"]) == ("listo", None)  # el documento no cambia


def test_con_llave_el_cliente_es_de_anthropic_sin_reintentos_y_con_tiempo_limite():
    """Solo arma el cliente: no llama a nada. La llave es falsa."""
    ruta._cliente.cache_clear()
    cliente = ruta.cliente_ia(Config(_env_file=None, anthropic_api_key="llave-falsa-de-prueba"), CFG)
    assert isinstance(cliente, anthropic.Anthropic)
    assert cliente.max_retries == 0
    assert cliente.timeout == CFG.creador_timeout_s <= 50
    assert ruta.cliente_ia(Config(_env_file=None, anthropic_api_key=""), CFG) is None
    ruta._cliente.cache_clear()


def test_generar_un_documento_que_no_existe_404(ctx):
    error(ctx.cliente.post(f"{BASE}/{NO_EXISTE}/generar"), 404, "NO_ENCONTRADO")
    error(ctx.cliente.post(f"{BASE}/no-es-un-uuid/generar"), 422, "VALIDACION")
    assert ctx.ia.llamadas == []


def test_respuesta_buena_guarda_preguntas_en_borrador_con_origen_ia(ctx):
    documento = ctx.subir()
    ctx.responde(respuesta(preguntas=[VF_HORARIO, OM_ALTERADO]))
    generado = ctx.generar(documento["id"])

    assert (generado["estado"], generado["preguntas_generadas"], generado["error"]) == ("listo", 2, None)
    preguntas = ctx.preguntas()
    assert len(preguntas) == 2
    for p in preguntas:
        assert (p.estado, p.origen, p.documento_id, p.creada_por) == ("borrador", "ia", UUID(documento["id"]), MARTA.id)
        assert p.cita_verificada is True
        assert p.curso is None and p.revisada_por is None and p.imagen is None
        assert p.id.startswith("ia-")
        assert not errores_contrato("pregunta_admin", como_pregunta_admin(p))
    por_enunciado = {p.enunciado: p for p in preguntas}
    om = por_enunciado[OM_ALTERADO["enunciado"]]
    assert (om.tipo, om.correcta, om.grupo, om.habilidad_id) == ("opcion_multiple", 0, "socioemocional", "empatia")
    assert om.fuentes == [
        {"tipo": "documento", "referencia": TITULO, "texto": CITA_ALTERADO, "documento_id": documento["id"]}
    ]
    with ctx.sesion() as s:  # sin imagen: NULL de SQL, no el null de JSON que rechaza preguntas_imagen_check
        assert s.scalar(select(func.count()).where(m.Pregunta.imagen.is_(None))) == 2
    vf = por_enunciado[VF_HORARIO["enunciado"]]
    assert (vf.opciones, vf.fuentes[0]["texto"]) == (["Verdadero", "Falso"], CITA_HORARIO)


def test_el_documento_queda_procesando_mientras_la_ia_escribe(ctx):
    documento = ctx.subir()
    vistos = []

    def mirar(_):
        with ctx.sesion() as s:
            vistos.append(s.get(m.Documento, UUID(documento["id"])).estado)

    ctx.responde(respuesta(preguntas=[VF_HORARIO]), al_llamar=mirar)
    assert ctx.generar(documento["id"])["estado"] == "listo"
    assert vistos == ["procesando"]


def test_cita_inventada_se_guarda_sin_verificar(ctx):
    documento = ctx.subir()
    ctx.responde(respuesta(preguntas=[VF_HORARIO, OM_INVENTADA]))
    assert ctx.generar(documento["id"])["preguntas_generadas"] == 2

    verificada = {p.enunciado: p.cita_verificada for p in ctx.preguntas()}
    assert verificada == {VF_HORARIO["enunciado"]: True, OM_INVENTADA["enunciado"]: False}
    inventada = next(p for p in ctx.preguntas() if not p.cita_verificada)
    assert inventada.estado == "borrador"
    assert inventada.fuentes[0]["texto"] == OM_INVENTADA["cita"]


@pytest.mark.parametrize(
    ("respuesta_ia", "mensaje"),
    [
        (respuesta("esto no es JSON"), creador.MENSAJE_ILEGIBLE),
        (respuesta('{"preguntas": "ninguna"}'), creador.MENSAJE_ILEGIBLE),
        (respuesta(preguntas=[VF_HORARIO | {"opciones": ["Sí", "No"]}, OM_ALTERADO | {"correcta": 7}]),
         creador.MENSAJE_SIN_PREGUNTAS),
        (respuesta(preguntas=[VF_HORARIO], stop_reason="refusal", categoria="general_harms"), creador.MENSAJE_RECHAZO),
        (respuesta('{"preguntas": [', stop_reason="max_tokens"), creador.MENSAJE_INCOMPLETA),
        (anthropic.APITimeoutError(request=None), creador.MENSAJE_TIEMPO),  # type: ignore[arg-type]
        (RuntimeError("algo que nadie esperaba"), ruta.MENSAJE_FALLA_INTERNA),
    ],
    ids=["no-json", "sin-lista", "no-cumple-schema", "refusal", "max-tokens", "timeout", "inesperado"],
)
def test_si_la_ia_falla_el_documento_queda_en_error_con_mensaje(ctx, respuesta_ia, mensaje):
    documento = ctx.subir()
    ctx.responde(respuesta_ia)
    generado = ctx.generar(documento["id"])
    assert (generado["estado"], generado["error"], generado["preguntas_generadas"]) == ("error", mensaje, 0)
    assert ctx.preguntas() == []
    assert ctx.cliente.get(BASE).json()["documentos"][0]["estado"] == "error"


def test_refusal_explica_que_revisar(ctx):
    documento = ctx.subir()
    ctx.responde(respuesta(preguntas=[], stop_reason="refusal", categoria="cyber"))
    assert "atención a la ciudadanía" in ctx.generar(documento["id"])["error"]


def test_generar_de_nuevo_despues_de_un_error_lo_limpia_y_suma(ctx):
    documento = ctx.subir()
    ctx.responde(respuesta(preguntas=[VF_HORARIO]))
    assert ctx.generar(documento["id"])["preguntas_generadas"] == 1

    ctx.responde(respuesta("no es JSON"))
    fallido = ctx.generar(documento["id"])
    assert (fallido["estado"], fallido["preguntas_generadas"]) == ("error", 1)  # las de antes se quedan

    ctx.responde(respuesta(preguntas=[VF_HORARIO, OM_ALTERADO]))  # la VF ya existe: no se repite
    otra_vez = ctx.generar(documento["id"])
    assert (otra_vez["estado"], otra_vez["error"], otra_vez["preguntas_generadas"]) == ("listo", None, 2)
    assert sorted(p.enunciado for p in ctx.preguntas()) == sorted([VF_HORARIO["enunciado"], OM_ALTERADO["enunciado"]])
    # A la IA se le pasan las que ya existen para que no las repita.
    assert VF_HORARIO["enunciado"] in ctx.ia.llamadas[0]["messages"][0]["content"]


def test_cada_llamada_usa_el_trozo_siguiente_de_un_documento_largo(ctx):
    app.dependency_overrides[config_creador] = lambda: ConfigCreador(
        _env_file=None, creador_max_caracteres=2_000, creador_preguntas_por_llamada=1
    )
    relleno = "\n\n".join(f"Sección {i}. " + "Texto de ejemplo para practicar la atención. " * 30 for i in range(3))
    documento = ctx.subir(texto=f"{TEXTO}\n\n{relleno}")

    mensajes = []
    for pregunta in (VF_HORARIO, OM_ALTERADO):
        ctx.responde(respuesta(preguntas=[pregunta]))
        ctx.generar(documento["id"])
        mensajes.append(ctx.ia.llamadas[0]["messages"][0]["content"])
    assert "Este es el trozo 1 de" in mensajes[0] and "Este es el trozo 2 de" in mensajes[1]
    assert all(p.cita_verificada for p in ctx.preguntas())  # la cita se busca en todo el documento


def test_se_guardan_solo_las_validas_y_cuentan_solo_esas(ctx):
    documento = ctx.subir()
    ctx.responde(respuesta(preguntas=[VF_HORARIO, OM_ALTERADO | {"opciones": ["Una", "Dos"]}, "no es pregunta"]))
    generado = ctx.generar(documento["id"])
    assert generado["preguntas_generadas"] == 1
    assert [p.enunciado for p in ctx.preguntas()] == [VF_HORARIO["enunciado"]]


# Detalles del repositorio -------------------------------------------------------------------------


def test_id_de_pregunta_cumple_el_patron_del_contrato():
    ids = {nuevo_id_pregunta() for _ in range(200)}
    assert len(ids) == 200
    esquema_id = {"type": "string", "pattern": "^[a-z0-9]+(-[a-z0-9]+)*$", "maxLength": 80}
    from jsonschema import Draft202012Validator

    assert all(Draft202012Validator(esquema_id).is_valid(i) for i in ids)


def test_las_consultas_compilan_para_postgres():
    """Lo que corre en Supabase: las sentencias del repositorio se arman igual con el dialecto de Postgres."""
    sql: list[str] = []

    class SesionQueAnota:
        def execute(self, sentencia, *args):
            sql.append(str(sentencia.compile(dialect=postgresql.dialect())))
            raise _Alto

    repo = RepositorioDocumentos(SesionQueAnota())  # type: ignore[arg-type]
    for llamada in (
        repo.listar,
        lambda: repo.documento(NO_EXISTE),
        lambda: repo.crear("Título", "Texto", MARTA.id),
        lambda: repo.con_texto(NO_EXISTE),
        lambda: repo.poner_estado(NO_EXISTE, "error", "x"),
        repo.habilidades,
        lambda: repo.enunciados(NO_EXISTE),
    ):
        with pytest.raises(_Alto):
            llamada()
    assert "ORDER BY documentos.creado DESC" in sql[0]
    assert "RETURNING documentos.id" in sql[2]
    assert "LIMIT" in sql[-1]


class _Alto(Exception):
    pass

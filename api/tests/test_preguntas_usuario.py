"""Rutas del usuario con preguntas y dominio (HAC-25): /v1/preguntas/siguiente, /v1/preguntas/{id}/respuesta y
/v1/dominio.

Sin base: `usuario_actual`, el repositorio del motor y el reloj se reemplazan con `app.dependency_overrides`.
Cada salida se valida contra su schema de `contratos/`. Las consultas SQL reales se prueban en
`test_preguntas_usuario_integracion.py` (con un Postgres local) y aquí solo se compilan.
"""

import copy
import inspect
import json
import re
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql
from test_practica import ADMIN, ADMIN_DEMO, OTRO, SERVIDOR_OTRO, SERVIDOR_USUARIO, SIN_SERVIDOR, USUARIO, error, ok

from app.auth import usuario_actual
from app.db.modelos import DIMENSION_DE_HABILIDAD
from app.esquemas import Perfil
from app.main import app
from app.motor.bkt import P_L0, actualizar_bkt, para_guardar
from app.motor.config import ConfigMotor, config_motor
from app.motor.elo import actualizar_elo
from app.motor.repositorio import FilaPregunta, RepositorioMotor, repositorio_motor
from app.motor.selector import Candidata, EstadoHabilidad, FilaHistorial
from app.motor.servicio import ahora_utc

EJEMPLOS = Path(__file__).resolve().parents[2] / "contratos" / "ejemplos"


def ejemplo(nombre: str) -> dict[str, Any]:
    return json.loads((EJEMPLOS / f"{nombre}.json").read_text(encoding="utf-8"))


AHORA = datetime(2026, 12, 12, 15, 0, tzinfo=UTC)  # 10:00 a. m. en Bogotá
USUARIO_DEMO = USUARIO.model_copy(update={"es_demo": True})  # «Probar como usuario» (SPEC §14)
DIA = timedelta(days=1)

# Preguntas ficticias: las de los ejemplos de contratos/ y una de verdadero o falso sin habilidad.
ALTERADO_P1 = ejemplo("pregunta_admin")  # aprobada, manejo_conflicto, correcta 1
HORARIOS = ejemplo("pregunta_admin.ia") | {"id": "ia-horarios", "estado": "aprobada"}  # gestion_peticiones, fuente doc.
BORRADOR = ejemplo("pregunta_admin.ia")  # la IA la propuso y nadie la ha aprobado
ALTERADO_P4 = ejemplo("pregunta.verdadero_falso") | {
    "habilidad": None,
    "curso": "curso-alterado",
    "correcta": 0,
    "explicacion": "El Manual pide avisar a la persona líder del punto cuando la situación se sale de control.",
    "fuentes": [{"tipo": "manual", "referencia": "Manual V3, capítulo III, página 61", "texto": "Informe a la persona "
                 "líder del punto de atención.", "capitulo": "III", "pagina": 61}],
    "estado": "aprobada",
    "dificultad_b": 0.0,
}
DESCARTADA = ALTERADO_P1 | {"id": "alterado-p9", "estado": "descartada"}
PREGUNTAS = [ALTERADO_P1, HORARIOS, BORRADOR, ALTERADO_P4, DESCARTADA]

HABILIDADES = {  # como la semilla de la migración 0002
    "empatia": "Empatía",
    "lenguaje_claro": "Lenguaje claro",
    "manejo_conflicto": "Manejo de conflicto",
    "gestion_peticiones": "Gestión de peticiones",
}
CRITERIOS = ["empatia", "claridad", "solucion", "plazo"]


@dataclass
class RespuestaGuardada:
    servidor_id: UUID
    pregunta_id: str
    elegida: int
    correcta: bool
    creada: datetime


@dataclass
class EventoGuardado:
    perfil_id: UUID
    tipo: str
    datos: dict[str, Any]
    creado: datetime


@dataclass
class RepositorioMotorFalso:
    """Los mismos métodos de RepositorioMotor, en memoria."""

    preguntas: dict[str, dict[str, Any]] = field(default_factory=lambda: {p["id"]: copy.deepcopy(p) for p in PREGUNTAS})
    tabla_habilidades: dict[str, tuple[str, list[str]]] = field(
        default_factory=lambda: {h: (nombre, list(CRITERIOS)) for h, nombre in HABILIDADES.items()}
    )
    servidores: dict[UUID, UUID | None] = field(
        default_factory=lambda: {USUARIO.id: SERVIDOR_USUARIO, OTRO.id: SERVIDOR_OTRO, SIN_SERVIDOR.id: None}
    )
    alias: dict[UUID, str] = field(default_factory=dict)
    dominio: dict[tuple[UUID, str], EstadoHabilidad] = field(default_factory=dict)
    respuestas: dict[UUID, RespuestaGuardada] = field(default_factory=dict)
    eventos: list[EventoGuardado] = field(default_factory=list)
    casos_de_respuestas: dict[UUID, list[str]] = field(default_factory=dict)  # respuesta de la práctica → habilidades
    bloqueos: list[str] = field(default_factory=list)
    confirmaciones: int = 0

    def servidor_de(self, perfil_id: UUID, bloquear: bool = False) -> UUID | None:
        if bloquear:
            self.bloqueos.append("perfil")
        return self.servidores.get(perfil_id)

    def crear_servidor(self, perfil_id: UUID, alias: str) -> UUID:
        servidor_id = uuid.uuid4()
        self.servidores[perfil_id], self.alias[servidor_id] = servidor_id, alias
        return servidor_id

    def candidatas(self) -> list[Candidata]:
        return [Candidata(p["id"], p["habilidad"], p["dificultad_b"]) for p in self.preguntas.values()
                if p["estado"] == "aprobada"]

    def pregunta(self, pregunta_id: str, bloquear: bool = False) -> FilaPregunta | None:
        p = self.preguntas.get(pregunta_id)
        if p is None or p["estado"] != "aprobada":
            return None
        if bloquear:
            self.bloqueos.append("pregunta")
        return FilaPregunta(p["id"], p["tipo"], p["enunciado"], p["opciones"], p["correcta"], p["explicacion"],
                            p["fuentes"], p["habilidad"], p["curso"], p.get("imagen"), p["dificultad_b"])

    def guardar_dificultad(self, pregunta_id: str, dificultad_b: float) -> None:
        self.preguntas[pregunta_id]["dificultad_b"] = dificultad_b

    def historial(self, servidor_id: UUID) -> list[FilaHistorial]:
        filas: dict[str, FilaHistorial] = {}
        for r in self.respuestas.values():
            if r.servidor_id == servidor_id:
                f = filas.get(r.pregunta_id)
                h = self.preguntas[r.pregunta_id]["habilidad"]
                filas[r.pregunta_id] = FilaHistorial(r.pregunta_id, h, min(r.creada, f.primera) if f else r.creada,
                                                     max(r.creada, f.ultima) if f else r.creada)
        return list(filas.values())

    def crear_respuesta(
        self, servidor_id: UUID, pregunta_id: str, elegida: int, correcta: bool, creada: datetime
    ) -> UUID:
        respuesta_id = uuid.uuid4()
        self.respuestas[respuesta_id] = RespuestaGuardada(servidor_id, pregunta_id, elegida, correcta, creada)
        return respuesta_id

    def habilidades(self) -> list[tuple[str, str]]:
        return sorted((h, nombre) for h, (nombre, _) in self.tabla_habilidades.items())

    def dimensiones(self) -> dict[str, str]:
        return {h: DIMENSION_DE_HABILIDAD[h] for h in sorted(self.tabla_habilidades)}

    def criterios(self, habilidad_ids: list[str]) -> dict[str, list[str]]:
        return {h: c for h, (_, c) in self.tabla_habilidades.items() if h in habilidad_ids}

    def habilidades_de_respuesta(self, respuesta_id: UUID) -> list[str]:
        return self.casos_de_respuestas.get(respuesta_id, [])

    def estados(self, servidor_id: UUID) -> dict[str, EstadoHabilidad]:
        return {h: e for (s, h), e in self.dominio.items() if s == servidor_id}

    def estado_para_actualizar(self, servidor_id: UUID, habilidad_id: str) -> EstadoHabilidad:
        self.bloqueos.append(f"dominio:{habilidad_id}")
        return self.dominio.setdefault((servidor_id, habilidad_id), EstadoHabilidad())

    def guardar_estado(self, servidor_id: UUID, habilidad_id: str, estado: EstadoHabilidad, ahora: datetime) -> None:
        assert (servidor_id, habilidad_id) in self.dominio, "primero estado_para_actualizar (bloquea la fila)"
        self.dominio[(servidor_id, habilidad_id)] = estado

    def registrar_evento(self, perfil_id: UUID, tipo: str, datos: dict[str, Any], creado: datetime) -> None:
        json.dumps(datos)  # va a una columna jsonb
        self.eventos.append(EventoGuardado(perfil_id, tipo, datos, creado))

    def confirmar(self) -> None:
        self.confirmaciones += 1


@dataclass
class Contexto:
    perfil: Perfil = field(default_factory=lambda: USUARIO)
    ahora: datetime = AHORA
    dias_repaso: str = "1,3,7,90"
    nuevas_por_dia: int = 1


@pytest.fixture
def repo() -> RepositorioMotorFalso:
    return RepositorioMotorFalso()


@pytest.fixture
def ctx() -> Contexto:
    return Contexto()


@pytest.fixture
def cliente(repo, ctx) -> TestClient:
    app.dependency_overrides[usuario_actual] = lambda: ctx.perfil
    app.dependency_overrides[repositorio_motor] = lambda: repo
    app.dependency_overrides[ahora_utc] = lambda: ctx.ahora
    app.dependency_overrides[config_motor] = lambda: ConfigMotor(
        _env_file=None, dias_repaso=ctx.dias_repaso, habilidades_nuevas_por_dia=ctx.nuevas_por_dia
    )
    yield TestClient(app)
    app.dependency_overrides.clear()


def siguiente(cliente: TestClient) -> dict:
    cuerpo = ok(cliente.get("/v1/preguntas/siguiente"), "pregunta")
    assert not {"correcta", "explicacion", "fuentes", "estado", "dificultad_b"} & set(cuerpo)
    return cuerpo


def responder(cliente: TestClient, pregunta_id: str, elegida: int):
    return cliente.post(f"/v1/preguntas/{pregunta_id}/respuesta", json={"elegida": elegida})


RUTAS = [
    ("get", "/v1/preguntas/siguiente", None),
    ("post", "/v1/preguntas/alterado-p1/respuesta", {"elegida": 1}),
    ("get", "/v1/dominio", None),
]


# Permisos -------------------------------------------------------------------------------------


@pytest.mark.parametrize(("metodo", "ruta", "cuerpo"), RUTAS)
def test_sin_token_401(metodo, ruta, cuerpo, repo):
    app.dependency_overrides[repositorio_motor] = lambda: repo
    try:
        r = TestClient(app).request(metodo, ruta, json=cuerpo)
    finally:
        app.dependency_overrides.clear()
    error(r, 401, "NO_AUTENTICADO")


@pytest.mark.parametrize("admin", [ADMIN, ADMIN_DEMO], ids=["admin", "admin_demo"])
@pytest.mark.parametrize(("metodo", "ruta", "cuerpo"), RUTAS)
def test_el_admin_no_practica_403(cliente, ctx, repo, admin, metodo, ruta, cuerpo):
    ctx.perfil = admin
    error(cliente.request(metodo, ruta, json=cuerpo), 403, "SIN_PERMISO")
    assert repo.respuestas == {} and repo.eventos == [] and repo.dominio == {} and repo.confirmaciones == 0


def test_admin_con_cuerpo_invalido_tambien_403(cliente, ctx):
    ctx.perfil = ADMIN
    error(cliente.post("/v1/preguntas/alterado-p1/respuesta", json={"nada": 1}), 403, "SIN_PERMISO")


# GET /v1/preguntas/siguiente ------------------------------------------------------------------


def test_siguiente_sin_la_correcta_y_solo_aprobadas(cliente, repo):
    repo.preguntas["ia-horarios"]["estado"] = "borrador"
    assert siguiente(cliente) == ejemplo("pregunta")  # alterado-p1: las de habilidad van antes
    ok(responder(cliente, "alterado-p1", 1), "resultado_pregunta")
    assert siguiente(cliente) == ejemplo("pregunta.verdadero_falso") | {"habilidad": None, "curso": "curso-alterado"}
    ok(responder(cliente, "alterado-p4", 0), "resultado_pregunta")
    error(cliente.get("/v1/preguntas/siguiente"), 404, "NO_ENCONTRADO")  # ni borradores ni descartadas


def test_siguiente_una_habilidad_nueva_por_dia(cliente, ctx):
    # Las dos habilidades son nuevas y empatan en 0,30: desempata el id (gestion_peticiones).
    assert siguiente(cliente)["id"] == "ia-horarios"
    ok(responder(cliente, "ia-horarios", 1), "resultado_pregunta")
    # manejo_conflicto sería la segunda habilidad nueva del día: va la que no tiene habilidad.
    assert siguiente(cliente)["id"] == "alterado-p4"
    ok(responder(cliente, "alterado-p4", 0), "resultado_pregunta")
    cuerpo = error(cliente.get("/v1/preguntas/siguiente"), 404, "NO_ENCONTRADO")
    assert "mañana" in cuerpo["mensaje"]
    ctx.ahora = AHORA + DIA  # al día siguiente ya puede empezar otra
    assert siguiente(cliente)["id"] == "alterado-p1"


def test_siguiente_con_imagen(cliente, repo):
    """`imagen` sale solo cuando la pregunta tiene una, tal como está guardada."""
    repo.preguntas["ia-horarios"]["estado"] = "borrador"
    repo.preguntas["alterado-p1"]["imagen"] = ejemplo("imagen")
    assert siguiente(cliente) == ejemplo("pregunta.imagen")
    sin_credito = {"url": "https://ejemplo.test/escena.webp", "alt": "Una ventanilla vacía.", "otro": "no sale"}
    repo.preguntas["alterado-p1"]["imagen"] = sin_credito
    assert siguiente(cliente)["imagen"] == {"url": "https://ejemplo.test/escena.webp", "alt": "Una ventanilla vacía."}
    repo.preguntas["alterado-p1"]["imagen"] = None
    assert "imagen" not in siguiente(cliente)


def test_tope_de_habilidades_nuevas_en_configuracion(cliente, ctx):
    ctx.nuevas_por_dia = 2
    assert siguiente(cliente)["id"] == "ia-horarios"
    ok(responder(cliente, "ia-horarios", 1), "resultado_pregunta")
    assert siguiente(cliente)["id"] == "alterado-p1"  # con 2 por día, manejo_conflicto ya puede empezar hoy


def test_la_cuenta_demo_no_se_queda_en_vuelve_manana(cliente, ctx, repo):
    """Sin tope de habilidades nuevas y, cuando se acaban, repite la que respondió hace más tiempo."""
    ctx.perfil = USUARIO_DEMO
    vistas = []
    for minuto in range(5):
        ctx.ahora = AHORA + timedelta(minutes=minuto)
        vistas.append(siguiente(cliente)["id"])
        ok(responder(cliente, vistas[-1], 1), "resultado_pregunta")
    # gestion_peticiones queda en 0,71 tras acertar; manejo_conflicto (nueva, 0,30) entra el mismo día.
    assert vistas[:3] == ["ia-horarios", "alterado-p1", "alterado-p4"]
    assert vistas[3:] == ["ia-horarios", "alterado-p1"]  # repite en orden: la más antigua primero
    # Cada respuesta de la demo cuenta, también las repetidas.
    assert len(repo.respuestas) == 5 and len(repo.eventos) == 5
    assert repo.dominio[(SERVIDOR_USUARIO, "gestion_peticiones")].intentos == 2


def test_la_demo_sin_preguntas_aprobadas_tambien_404(cliente, ctx, repo):
    ctx.perfil = USUARIO_DEMO
    for p in repo.preguntas.values():
        p["estado"] = "borrador"
    error(cliente.get("/v1/preguntas/siguiente"), 404, "NO_ENCONTRADO")


def test_siguiente_sin_aprobadas_404(cliente, repo):
    for p in repo.preguntas.values():
        p["estado"] = "borrador"
    assert error(cliente.get("/v1/preguntas/siguiente"), 404, "NO_ENCONTRADO")["mensaje"] == (
        "Todavía no hay preguntas para practicar."
    )


def test_siguiente_usuario_sin_servidor(cliente, ctx, repo):
    ctx.perfil = SIN_SERVIDOR
    assert siguiente(cliente)["id"] == "ia-horarios"
    assert repo.servidores[SIN_SERVIDOR.id] is None  # leer no crea nada


def test_siguiente_trae_el_repaso_vencido(cliente, repo, ctx):
    """Dominó gestion_peticiones hace 91 días y no la ha repasado: va el repaso de 90, aunque otra tenga menor P(L)."""
    repo.dominio[(SERVIDOR_USUARIO, "gestion_peticiones")] = EstadoHabilidad(0.97, 1.0, 12, AHORA - 91 * DIA)
    repo.dominio[(SERVIDOR_USUARIO, "manejo_conflicto")] = EstadoHabilidad(0.40, 0.0, 3, None)
    assert siguiente(cliente)["id"] == "ia-horarios"


def test_las_respuestas_de_otra_persona_no_cuentan(cliente, ctx):
    ok(responder(cliente, "ia-horarios", 1), "resultado_pregunta")
    assert siguiente(cliente)["id"] == "alterado-p4"
    ctx.perfil = OTRO
    assert siguiente(cliente)["id"] == "ia-horarios"


# POST /v1/preguntas/{id}/respuesta --------------------------------------------------------------


def test_respuesta_correcta_devuelve_el_resultado_del_contrato(cliente):
    assert ok(responder(cliente, "alterado-p1", 1), "resultado_pregunta") == ejemplo("resultado_pregunta")


def test_respuesta_incorrecta_con_fuente_de_documento(cliente):
    assert ok(responder(cliente, "ia-horarios", 0), "resultado_pregunta") == ejemplo("resultado_pregunta.fallo")


def test_respuesta_guarda_y_mueve_bkt_y_elo(cliente, repo):
    ok(responder(cliente, "alterado-p1", 1), "resultado_pregunta")
    [guardada] = repo.respuestas.values()
    assert guardada == RespuestaGuardada(SERVIDOR_USUARIO, "alterado-p1", 1, True, AHORA)
    estado = repo.dominio[(SERVIDOR_USUARIO, "manejo_conflicto")]
    theta, b = actualizar_elo(0.0, 0.0, True)
    assert estado == EstadoHabilidad(para_guardar(actualizar_bkt(P_L0, True)), theta, 1, None)
    assert estado.p_dominio == 0.7098 and theta == pytest.approx(0.15)
    assert repo.preguntas["alterado-p1"]["dificultad_b"] == pytest.approx(b) == pytest.approx(-0.15)
    assert repo.bloqueos == ["pregunta", "perfil", "dominio:manejo_conflicto"]  # siempre en este orden
    assert repo.confirmaciones == 1


def test_respuesta_registra_el_evento(cliente, repo):
    ok(responder(cliente, "alterado-p1", 0), "resultado_pregunta")
    [evento] = repo.eventos
    [respuesta_id] = repo.respuestas
    assert (evento.perfil_id, evento.tipo, evento.creado) == (USUARIO.id, "respuesta_pregunta", AHORA)
    assert evento.datos == {
        "respuesta_id": str(respuesta_id),
        "pregunta_id": "alterado-p1",
        "habilidad_id": "manejo_conflicto",
        "curso": "curso-alterado",
        "correcta": False,
        "repaso_dias": None,
        "p_dominio_antes": 0.30,
        "p_dominio_despues": para_guardar(actualizar_bkt(0.30, False)),
    }


def test_un_fallo_sube_la_dificultad_y_baja_theta(cliente, repo):
    ok(responder(cliente, "alterado-p1", 3), "resultado_pregunta")
    estado = repo.dominio[(SERVIDOR_USUARIO, "manejo_conflicto")]
    assert estado.theta == pytest.approx(-0.15) and repo.preguntas["alterado-p1"]["dificultad_b"] == pytest.approx(0.15)
    assert estado.p_dominio == para_guardar(actualizar_bkt(0.30, False)) < 0.30


def test_respuesta_a_pregunta_sin_habilidad_no_mueve_el_motor(cliente, repo):
    assert ok(responder(cliente, "alterado-p4", 0), "resultado_pregunta")["correcta"] is True
    assert repo.dominio == {} and repo.preguntas["alterado-p4"]["dificultad_b"] == 0.0
    [guardada] = repo.respuestas.values()
    assert (guardada.pregunta_id, guardada.correcta) == ("alterado-p4", True)
    [evento] = repo.eventos
    assert evento.datos["habilidad_id"] is None and evento.datos["p_dominio_antes"] is None


def test_dominada_en_la_primera_vez_que_llega_a_095(cliente, repo, ctx):
    repo.dominio[(SERVIDOR_USUARIO, "manejo_conflicto")] = EstadoHabilidad(0.94, 0.5, 6, None)
    ok(responder(cliente, "alterado-p1", 1), "resultado_pregunta")
    estado = repo.dominio[(SERVIDOR_USUARIO, "manejo_conflicto")]
    assert estado.p_dominio >= 0.95 and estado.dominada_en == AHORA and estado.intentos == 7
    # Una semana después falla: P(L) baja, pero la fecha de dominio se queda (los repasos cuentan desde ahí).
    ctx.ahora = AHORA + 7 * DIA
    ok(responder(cliente, "alterado-p1", 0), "resultado_pregunta")
    estado = repo.dominio[(SERVIDOR_USUARIO, "manejo_conflicto")]
    assert estado.p_dominio < 0.95 and estado.dominada_en == AHORA


def test_el_repaso_de_90_dias_queda_en_el_evento(cliente, repo, ctx):
    """El evento con repaso_dias = 90 es la «Recordación a 3 meses»."""
    dominada_en = AHORA - 91 * DIA
    repo.dominio[(SERVIDOR_USUARIO, "gestion_peticiones")] = EstadoHabilidad(0.97, 1.0, 12, dominada_en)
    repo.respuestas[uuid.uuid4()] = RespuestaGuardada(SERVIDOR_USUARIO, "ia-horarios", 1, True, dominada_en + 8 * DIA)
    ok(responder(cliente, "ia-horarios", 1), "resultado_pregunta")
    assert repo.eventos[-1].datos["repaso_dias"] == 90 and repo.eventos[-1].datos["correcta"] is True
    # El siguiente ya no es repaso.
    ctx.ahora = AHORA + 8 * DIA
    ok(responder(cliente, "ia-horarios", 1), "resultado_pregunta")
    assert repo.eventos[-1].datos["repaso_dias"] is None


def test_repetida_en_la_semana_no_cuenta_dos_veces(cliente, repo, ctx):
    primero = ok(responder(cliente, "alterado-p1", 1), "resultado_pregunta")
    estado = repo.dominio[(SERVIDOR_USUARIO, "manejo_conflicto")]
    b = repo.preguntas["alterado-p1"]["dificultad_b"]
    # Un reintento del front, o la misma pregunta dentro de 7 días: devuelve el resultado y no mueve nada.
    ctx.ahora = AHORA + 6 * DIA
    assert ok(responder(cliente, "alterado-p1", 1), "resultado_pregunta") == primero
    assert ok(responder(cliente, "alterado-p1", 0), "resultado_pregunta")["correcta"] is False
    assert len(repo.respuestas) == 1 and len(repo.eventos) == 1
    assert repo.dominio[(SERVIDOR_USUARIO, "manejo_conflicto")] == estado
    assert repo.preguntas["alterado-p1"]["dificultad_b"] == b
    # A los 7 días vuelve a contar.
    ctx.ahora = AHORA + 7 * DIA
    ok(responder(cliente, "alterado-p1", 1), "resultado_pregunta")
    assert len(repo.respuestas) == 2 and repo.dominio[(SERVIDOR_USUARIO, "manejo_conflicto")].intentos == 2


@pytest.mark.parametrize("pregunta_id", ["no-existe", BORRADOR["id"], DESCARTADA["id"]])
def test_respuesta_a_pregunta_no_aprobada_404(cliente, repo, pregunta_id):
    error(responder(cliente, pregunta_id, 0), 404, "NO_ENCONTRADO")
    assert repo.respuestas == {} and repo.eventos == [] and repo.confirmaciones == 0


@pytest.mark.parametrize(
    "cuerpo",
    [{}, {"elegida": -1}, {"elegida": 5}, {"elegida": "1"}, {"elegida": True}, {"elegida": 1.5}, {"elegida": None},
     {"elegida": 1, "correcta": True}],
)
def test_respuesta_entrada_invalida_422(cliente, repo, cuerpo):
    error(cliente.post("/v1/preguntas/alterado-p1/respuesta", json=cuerpo), 422, "VALIDACION")
    assert repo.respuestas == {}


def test_opcion_que_no_existe_en_la_pregunta_422(cliente, repo):
    cuerpo = error(responder(cliente, "alterado-p4", 2), 422, "VALIDACION")  # verdadero o falso: solo 0 y 1
    assert "elegida" in cuerpo["mensaje"]
    error(responder(cliente, "alterado-p1", 4), 422, "VALIDACION")  # 4 opciones: de 0 a 3
    assert repo.respuestas == {} and repo.confirmaciones == 0


def test_usuario_sin_servidor_lo_crea_al_responder(cliente, ctx, repo):
    ctx.perfil = SIN_SERVIDOR
    ok(responder(cliente, "alterado-p1", 1), "resultado_pregunta")
    servidor_id = repo.servidores[SIN_SERVIDOR.id]
    assert servidor_id is not None and repo.alias[servidor_id] == "Ana"
    assert [r.servidor_id for r in repo.respuestas.values()] == [servidor_id]
    assert (servidor_id, "manejo_conflicto") in repo.dominio


def test_fuentes_tal_como_estan_guardadas(cliente, repo):
    """Los campos que la fuente no trae no se agregan; los que no son del contrato no salen."""
    repo.preguntas["alterado-p1"]["fuentes"] = [
        {"tipo": "otra", "referencia": "Guía de la OMS (2012), página 12", "texto": None,
         "nota": "Con palabras propias.", "detalle": {"tipo_original": "guia_oms"}, "campo_viejo": "no sale"},
    ]
    cuerpo = ok(responder(cliente, "alterado-p1", 1), "resultado_pregunta")
    assert cuerpo["fuentes"] == [{"tipo": "otra", "referencia": "Guía de la OMS (2012), página 12", "texto": None,
                                  "nota": "Con palabras propias.", "detalle": {"tipo_original": "guia_oms"}}]


# GET /v1/dominio --------------------------------------------------------------------------------


def test_dominio_inicial_todas_en_030(cliente):
    cuerpo = ok(cliente.get("/v1/dominio"), "dominio")
    assert cuerpo == {"habilidades": [
        {"id": h, "nombre": HABILIDADES[h], "p_dominio": 0.3, "nivel": "aprendiendo"} for h in sorted(HABILIDADES)
    ]}


def test_dominio_como_el_ejemplo_del_contrato(cliente, repo):
    repo.dominio[(SERVIDOR_USUARIO, "empatia")] = EstadoHabilidad(0.96, 1.2, 9, AHORA - DIA)
    repo.dominio[(SERVIDOR_USUARIO, "lenguaje_claro")] = EstadoHabilidad(0.71, 0.2, 2, None)
    repo.dominio[(SERVIDOR_USUARIO, "manejo_conflicto")] = EstadoHabilidad(0.45, -0.1, 4, None)
    repo.dominio[(SERVIDOR_OTRO, "gestion_peticiones")] = EstadoHabilidad(0.99, 2.0, 20, AHORA)  # de otra persona
    assert ok(cliente.get("/v1/dominio"), "dominio") == ejemplo("dominio")
    assert repo.confirmaciones == 0  # leer no escribe


def test_dominio_tras_responder(cliente):
    ok(responder(cliente, "alterado-p1", 1), "resultado_pregunta")
    [manejo] = [h for h in ok(cliente.get("/v1/dominio"), "dominio")["habilidades"] if h["id"] == "manejo_conflicto"]
    assert manejo == {"id": "manejo_conflicto", "nombre": "Manejo de conflicto", "p_dominio": 0.7098,
                      "nivel": "en_camino"}


def test_dominio_usuario_sin_servidor(cliente, ctx):
    ctx.perfil = SIN_SERVIDOR
    assert {h["p_dominio"] for h in ok(cliente.get("/v1/dominio"), "dominio")["habilidades"]} == {0.3}


def test_ahora_es_utc_con_zona():
    from app.motor.servicio import ahora_utc as reloj

    assert reloj().tzinfo is not None


# El repositorio falso y el real tienen la misma forma; las consultas compilan para Postgres ------


def _metodos(clase) -> dict[str, list[str]]:
    return {
        nombre: list(inspect.signature(f).parameters)
        for nombre, f in inspect.getmembers(clase, inspect.isfunction)
        if not nombre.startswith("_")
    }


def test_repositorio_falso_imita_al_real():
    assert _metodos(RepositorioMotorFalso) == _metodos(RepositorioMotor)


class Resultado:
    def __init__(self, valor):
        self.valor = valor

    def all(self):
        return self.valor or []

    def first(self):
        return self.valor

    one = scalar_one = scalar_one_or_none = first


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


def test_repositorio_real_lecturas():
    fila = (*(ALTERADO_P1[k] for k in ("id", "tipo", "enunciado", "opciones", "correcta", "explicacion", "fuentes")),
            "manejo_conflicto", "curso-alterado", ejemplo("imagen"), -0.15000000596046448)
    sesion = SesionQueAnota(
        [("alterado-p1", "manejo_conflicto", 0.0)],
        fila,
        [("alterado-p1", "manejo_conflicto", AHORA - DIA, AHORA)],
        [("empatia", 0.7097600102424622, 0.15000000596046448, 1, None)],
        [("empatia", "Empatía")],
        [("empatia", ["empatia", "claridad"])],
        ["empatia", "lenguaje_claro"],
    )
    repo = RepositorioMotor(sesion)
    assert repo.candidatas() == [Candidata("alterado-p1", "manejo_conflicto", 0.0)]
    assert "WHERE preguntas.estado = " in sesion.sql[-1] and sesion.parametros[-1]["estado_1"] == "aprobada"
    pregunta = repo.pregunta("alterado-p1", bloquear=True)
    assert pregunta.correcta == 1 and pregunta.dificultad_b == pytest.approx(-0.15)
    assert pregunta.imagen == ejemplo("imagen") and "preguntas.imagen" in sesion.sql[-1]
    assert sesion.sql[-1].endswith("FOR UPDATE") and "preguntas.estado = " in sesion.sql[-1]
    assert repo.historial(SERVIDOR_USUARIO) == [FilaHistorial("alterado-p1", "manejo_conflicto", AHORA - DIA, AHORA)]
    assert "min(respuestas_preguntas.creada)" in sesion.sql[-1] and "JOIN preguntas" in sesion.sql[-1]
    assert "GROUP BY respuestas_preguntas.pregunta_id, preguntas.habilidad_id" in sesion.sql[-1]
    # La columna es real: P(L) vuelve a 4 decimales.
    assert repo.estados(SERVIDOR_USUARIO) == {"empatia": EstadoHabilidad(0.7098, 0.15000000596046448, 1, None)}
    assert repo.habilidades() == [("empatia", "Empatía")] and "ORDER BY habilidades.id" in sesion.sql[-1]
    assert repo.criterios(["empatia"]) == {"empatia": ["empatia", "claridad"]}
    assert repo.habilidades_de_respuesta(uuid.uuid4()) == ["empatia", "lenguaje_claro"]
    assert "FROM casos JOIN respuestas ON respuestas.caso_id = casos.id" in sesion.sql[-1]
    assert repo.pregunta("no-existe") is None and not sesion.sql[-1].endswith("FOR UPDATE")
    assert repo.habilidades_de_respuesta(uuid.uuid4()) == []


def test_repositorio_real_escrituras():
    sesion = SesionQueAnota(None, (0.3, 0.0, 0, None), uuid.uuid4())
    repo = RepositorioMotor(sesion)
    assert repo.estado_para_actualizar(SERVIDOR_USUARIO, "empatia") == EstadoHabilidad()
    nueva, bloqueo = sesion.sql[-2:]
    assert nueva.startswith("INSERT INTO dominio") and nueva.endswith("ON CONFLICT DO NOTHING")
    assert bloqueo.startswith("SELECT dominio.p_dominio") and bloqueo.endswith("FOR UPDATE")
    repo.crear_respuesta(SERVIDOR_USUARIO, "alterado-p1", 1, True, AHORA)
    assert sesion.sql[-1].startswith("INSERT INTO respuestas_preguntas")
    assert sesion.sql[-1].endswith("RETURNING respuestas_preguntas.id") and sesion.parametros[-1]["creada"] == AHORA
    estado = EstadoHabilidad(0.7098, 0.15, 1, AHORA)
    repo.guardar_estado(SERVIDOR_USUARIO, "empatia", estado, AHORA)
    assert sesion.sql[-1].startswith("UPDATE dominio SET p_dominio=") and "actualizado=" in sesion.sql[-1]
    assert {k: sesion.parametros[-1][k] for k in ("p_dominio", "theta", "intentos", "dominada_en", "actualizado")} == {
        "p_dominio": 0.7098, "theta": 0.15, "intentos": 1, "dominada_en": AHORA, "actualizado": AHORA}
    repo.guardar_dificultad("alterado-p1", -0.15)
    assert sesion.sql[-1].startswith("UPDATE preguntas SET dificultad_b=") and "actualizada" not in sesion.sql[-1]
    repo.registrar_evento(USUARIO.id, "respuesta_pregunta", {"correcta": True}, AHORA)
    assert sesion.sql[-1].startswith("INSERT INTO eventos (perfil_id, tipo, datos, creado)")
    repo.servidor_de(USUARIO.id, bloquear=True)
    assert "FROM perfiles" in sesion.sql[-1] and sesion.sql[-1].endswith("FOR UPDATE")
    assert not sesion.confirmada
    repo.confirmar()
    assert sesion.confirmada

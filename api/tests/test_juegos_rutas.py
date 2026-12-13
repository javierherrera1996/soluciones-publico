"""Rutas de los juegos sin IA: /v1/juegos/{juego}/siguiente, /v1/juegos/{juego}/{id}/respuesta y
/v1/juegos/pregunta_manual/leccion.

Sin base: `usuario_actual`, el repositorio de juegos y el reloj se reemplazan con `app.dependency_overrides`.
Cada salida se valida contra su contrato. Las consultas SQL se compilan para Postgres al final.
"""

import copy
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql
from test_practica import ADMIN, ADMIN_DEMO, SERVIDOR_USUARIO, SIN_SERVIDOR, USUARIO, error, ok

from app.auth import usuario_actual
from app.juegos.repositorio import RepositorioJuegos, RespuestaLeccion, repositorio_juegos
from app.juegos.selector import ItemCandidato
from app.main import app
from app.motor.bkt import P_L0, actualizar_bkt, para_guardar
from app.motor.selector import EstadoHabilidad
from app.motor.servicio import ahora_utc

EJEMPLOS = Path(__file__).resolve().parents[2] / "contratos" / "ejemplos"


def ejemplo(nombre: str) -> dict[str, Any]:
    return json.loads((EJEMPLOS / f"{nombre}.json").read_text(encoding="utf-8"))


AHORA = datetime(2026, 12, 12, 15, 0, tzinfo=UTC)
USUARIO_DEMO = USUARIO.model_copy(update={"es_demo": True})
QLF = ejemplo("juego_que_le_falto_contenido")
TERM = ejemplo("juego_termometro_contenido")
FILA = ejemplo("juego_la_fila_contenido")
QLF_DIFICIL = copy.deepcopy(QLF) | {"id": "qlf-090", "dificultad_b": 2.5, "habilidades": ["gestion_peticiones"]}
BORRADOR = copy.deepcopy(QLF) | {"id": "qlf-091", "estado": "borrador"}
ITEMS = {"que_le_falto": [QLF, QLF_DIFICIL, BORRADOR], "termometro": [TERM], "la_fila": [FILA]}


@dataclass
class Partida:
    servidor_id: UUID
    item_id: str
    juego: str
    momento: str | None
    respuesta: dict
    aciertos: int
    total: int
    creada: datetime


@dataclass
class RepositorioJuegosFalso:
    """En memoria, con los mismos métodos que `RepositorioJuegos`."""

    items: dict[str, list[dict]] = field(default_factory=lambda: copy.deepcopy(ITEMS))
    servidores: dict[UUID, UUID] = field(default_factory=lambda: {USUARIO.id: SERVIDOR_USUARIO})
    dominio: dict[tuple[UUID, str], EstadoHabilidad] = field(default_factory=dict)
    partidas: list[Partida] = field(default_factory=list)
    eventos: list[tuple[UUID, str, dict, datetime]] = field(default_factory=list)
    respuestas_preguntas: list[tuple[UUID, str, str | None, bool, datetime]] = field(default_factory=list)
    confirmado: int = 0
    creados: list[UUID] = field(default_factory=list)

    def servidor_de(self, perfil_id, bloquear=False):
        return self.servidores.get(perfil_id)

    def crear_servidor(self, perfil_id, alias):
        nuevo = UUID(int=len(self.creados) + 99)
        self.creados.append(nuevo)
        self.servidores[perfil_id] = nuevo
        return nuevo

    def estados(self, servidor_id):
        return {h: e for (s, h), e in self.dominio.items() if s == servidor_id}

    def estado_para_actualizar(self, servidor_id, habilidad_id):
        return self.dominio.setdefault((servidor_id, habilidad_id), EstadoHabilidad())

    def guardar_estado(self, servidor_id, habilidad_id, estado, ahora):
        self.dominio[(servidor_id, habilidad_id)] = estado

    def registrar_evento(self, perfil_id, tipo, datos, creado):
        json.dumps(datos)  # `eventos.datos` es jsonb: tiene que poderse serializar
        self.eventos.append((perfil_id, tipo, datos, creado))

    def confirmar(self):
        self.confirmado += 1

    def candidatos(self, juego):
        return [ItemCandidato(i["id"], tuple(i["habilidades"]), i["dificultad_b"])
                for i in self.items[juego] if i["estado"] == "aprobado"]

    def item(self, juego, item_id):
        return next((copy.deepcopy(i) for i in self.items[juego] if i["id"] == item_id and i["estado"] == "aprobado"), None)

    def ultima_vez(self, servidor_id, juego):
        ultima: dict[str, datetime] = {}
        for p in self.partidas:
            if p.servidor_id == servidor_id and p.juego == juego:
                ultima[p.item_id] = max(ultima.get(p.item_id, p.creada), p.creada)
        return ultima

    def guardar_partida(self, servidor_id, item_id, juego, momento, respuesta, aciertos, total, creada):
        json.dumps(respuesta)
        self.partidas.append(Partida(servidor_id, item_id, juego, momento, respuesta, aciertos, total, creada))

    def respuestas_de_leccion(self, servidor_id, pregunta_ids, desde):
        primeras: dict[str, RespuestaLeccion] = {}
        for s, p, h, c, creada in sorted(self.respuestas_preguntas, key=lambda r: r[4]):
            if s == servidor_id and p in pregunta_ids and creada >= desde:
                primeras.setdefault(p, RespuestaLeccion(p, h, c))
        return [primeras[p] for p in pregunta_ids if p in primeras]


@dataclass
class Contexto:
    perfil: Any = field(default_factory=lambda: USUARIO)
    ahora: datetime = AHORA


@pytest.fixture
def repo() -> RepositorioJuegosFalso:
    return RepositorioJuegosFalso()


@pytest.fixture
def ctx() -> Contexto:
    return Contexto()


@pytest.fixture
def cliente(repo, ctx):
    app.dependency_overrides[usuario_actual] = lambda: ctx.perfil
    app.dependency_overrides[repositorio_juegos] = lambda: repo
    app.dependency_overrides[ahora_utc] = lambda: ctx.ahora
    yield TestClient(app)
    app.dependency_overrides.clear()


def responder(cliente, juego, item_id, cuerpo):
    return cliente.post(f"/v1/juegos/{juego}/{item_id}/respuesta", json=cuerpo)


# Siguiente ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("juego", ["que_le_falto", "termometro", "la_fila"])
def test_siguiente_da_un_caso_aprobado_sin_la_respuesta(cliente, juego):
    cuerpo = ok(cliente.get(f"/v1/juegos/{juego}/siguiente"), f"juego_{juego}")
    assert cuerpo["juego"] == juego and cuerpo["ficticio"] is True


def test_siguiente_elige_por_dificultad_y_respeta_la_habilidad(cliente, repo):
    # theta 0: QLF (b = -1, p = 0.73) está más cerca de 0.7 que QLF_DIFICIL (b = 2.5, p = 0.08); el borrador nunca sale
    assert ok(cliente.get("/v1/juegos/que_le_falto/siguiente"), "juego_que_le_falto")["id"] == "qlf-004"
    assert ok(cliente.get("/v1/juegos/que_le_falto/siguiente?habilidad=lenguaje_claro"), "juego_que_le_falto")["id"] == "qlf-004"
    repo.dominio[(SERVIDOR_USUARIO, "gestion_peticiones")] = EstadoHabilidad(0.5, theta=3.0)
    assert ok(cliente.get("/v1/juegos/que_le_falto/siguiente?habilidad=gestion_peticiones"), "juego_que_le_falto")["id"] == "qlf-090"


def test_siguiente_con_una_habilidad_que_no_existe_es_validacion(cliente):
    error(cliente.get("/v1/juegos/que_le_falto/siguiente?habilidad=volar"), 422, "VALIDACION")


def test_un_juego_que_no_existe_es_validacion(cliente):
    error(cliente.get("/v1/juegos/conversacion/siguiente"), 422, "VALIDACION")


def test_sin_casos_aprobados_no_encontrado(cliente, repo):
    repo.items["la_fila"] = []
    cuerpo = error(cliente.get("/v1/juegos/la_fila/siguiente"), 404, "NO_ENCONTRADO")
    assert "Todavía no hay casos" in cuerpo["mensaje"]


def test_no_repite_en_la_semana_pero_la_demo_si(cliente, repo, ctx):
    ok(responder(cliente, "la_fila", "fila-001", {"orden": ["gestante", "senora", "perro", "joven", "senor"]}), "juego_la_fila_resultado")
    cuerpo = error(cliente.get("/v1/juegos/la_fila/siguiente"), 404, "NO_ENCONTRADO")
    assert "Vuelve mañana" in cuerpo["mensaje"]
    ctx.ahora = AHORA + timedelta(days=8)
    assert ok(cliente.get("/v1/juegos/la_fila/siguiente"), "juego_la_fila")["id"] == "fila-001"
    ctx.ahora, ctx.perfil = AHORA, USUARIO_DEMO
    repo.servidores[USUARIO_DEMO.id] = SERVIDOR_USUARIO
    assert ok(cliente.get("/v1/juegos/la_fila/siguiente"), "juego_la_fila")["id"] == "fila-001"


def test_un_usuario_sin_servidor_igual_recibe_caso(cliente, ctx):
    ctx.perfil = SIN_SERVIDOR
    ok(cliente.get("/v1/juegos/termometro/siguiente"), "juego_termometro")


@pytest.mark.parametrize("perfil", [ADMIN, ADMIN_DEMO])
def test_un_admin_no_juega(cliente, ctx, perfil):
    ctx.perfil = perfil
    error(cliente.get("/v1/juegos/que_le_falto/siguiente"), 403, "SIN_PERMISO")
    error(responder(cliente, "que_le_falto", "qlf-004", {"marcadas": []}), 403, "SIN_PERMISO")
    error(cliente.post("/v1/juegos/pregunta_manual/leccion", json={"preguntas": ["a-1"]}), 403, "SIN_PERMISO")


# Responder ---------------------------------------------------------------------------------------


def _bkt(aciertos):
    p = P_L0
    for a in aciertos:
        p = actualizar_bkt(p, a)
    return para_guardar(p)


def test_que_le_falto_mueve_el_motor_guarda_la_partida_y_deja_el_evento(cliente, repo):
    cuerpo = ok(responder(cliente, "que_le_falto", "qlf-004", {"marcadas": ["fecha", "quien"], "momento": "calentamiento"}),
                "juego_que_le_falto_resultado")
    assert (cuerpo["aciertos"], cuerpo["total"], cuerpo["repetido"], cuerpo["momento"]) == (3, 5, False, "calentamiento")
    avance = {h["id"]: h for h in cuerpo["habilidades"]}
    assert avance["gestion_peticiones"]["p_dominio_despues"] == _bkt([True, False, False])
    assert avance["empatia"]["p_dominio_antes"] == P_L0
    assert repo.dominio[(SERVIDOR_USUARIO, "gestion_peticiones")].p_dominio == _bkt([True, False, False])
    assert repo.dominio[(SERVIDOR_USUARIO, "gestion_peticiones")].theta == 0.0  # solo P(L): el Elo no cambia
    [partida] = repo.partidas
    assert (partida.item_id, partida.aciertos, partida.total, partida.momento) == ("qlf-004", 3, 5, "calentamiento")
    [(perfil_id, tipo, datos, creado)] = repo.eventos
    assert (perfil_id, tipo, creado) == (USUARIO.id, "juego_completado", AHORA)
    assert datos == {"juego": "que_le_falto", "momento": "calentamiento", "aciertos": 3, "total": 5,
                     "habilidades": ["empatia", "gestion_peticiones", "lenguaje_claro"], "item_id": "qlf-004"}
    assert repo.confirmado == 1


def test_termometro_completo(cliente, repo):
    cuerpo = ok(responder(cliente, "termometro", "term-001", {"elegidas": ["a", "a", "a"], "momento": "reto"}),
                "juego_termometro_resultado")
    assert cuerpo["gano"] is True and cuerpo["animo_final"] == 80
    assert [p["nodo"] for p in cuerpo["recorrido"]] == ["t1", "t2-mejor", "t3-mejor"]
    assert repo.eventos[0][2]["habilidades"] == ["empatia", "manejo_conflicto"]


def test_la_fila_completa(cliente, repo):
    cuerpo = ok(responder(cliente, "la_fila", "fila-001", {"orden": ["gestante", "senora", "joven", "perro", "senor"],
                                                          "momento": "bonus"}), "juego_la_fila_resultado")
    assert cuerpo["orden_correcto"] == ["gestante", "senora", "perro", "joven", "senor"]
    assert (cuerpo["aciertos"], cuerpo["total"]) == (3, 5)
    assert repo.eventos[0][2]["momento"] == "bonus"


def test_repetir_en_la_semana_califica_pero_no_cuenta(cliente, repo):
    cuerpo = {"marcadas": ["fecha", "medio"]}
    ok(responder(cliente, "que_le_falto", "qlf-004", cuerpo), "juego_que_le_falto_resultado")
    otra = ok(responder(cliente, "que_le_falto", "qlf-004", cuerpo), "juego_que_le_falto_resultado")
    assert otra["repetido"] is True and otra["aciertos"] == 5
    assert all(h["p_dominio_antes"] is None for h in otra["habilidades"])
    assert len(repo.partidas) == 1 and len(repo.eventos) == 1


def test_la_demo_cuenta_cada_partida(cliente, repo, ctx):
    ctx.perfil = SIN_SERVIDOR.model_copy(update={"es_demo": True})
    for _ in range(2):
        assert not ok(responder(cliente, "la_fila", "fila-001", {"orden": ["gestante", "senora", "perro", "joven", "senor"]}),
                      "juego_la_fila_resultado")["repetido"]
    assert len(repo.partidas) == 2 and len(repo.eventos) == 2
    assert repo.creados  # la demo no tenía servidor: se le crea uno


@pytest.mark.parametrize("juego,item_id,cuerpo", [
    ("que_le_falto", "qlf-004", {"marcadas": ["inventada"]}),
    ("que_le_falto", "qlf-004", {"marcadas": ["Fecha!"]}),
    ("que_le_falto", "qlf-004", {"marcadas": [], "momento": "almuerzo"}),
    ("que_le_falto", "qlf-004", {"marcadas": [], "servidor_id": str(SERVIDOR_USUARIO)}),
    ("termometro", "term-001", {"elegidas": ["a", "a"]}),
    ("termometro", "term-001", {"elegidas": []}),
    ("la_fila", "fila-001", {"orden": ["gestante", "senora", "perro", "joven"]}),
    ("la_fila", "fila-001", {"orden": ["gestante", "gestante", "senora", "perro", "joven"]}),
])
def test_respuestas_que_no_encajan_son_validacion_y_no_guardan_nada(cliente, repo, juego, item_id, cuerpo):
    error(responder(cliente, juego, item_id, cuerpo), 422, "VALIDACION")
    assert not repo.partidas and not repo.eventos and not repo.dominio


def test_un_caso_que_no_existe_o_no_esta_aprobado(cliente):
    error(responder(cliente, "que_le_falto", "qlf-999", {"marcadas": []}), 404, "NO_ENCONTRADO")
    error(responder(cliente, "que_le_falto", "qlf-091", {"marcadas": []}), 404, "NO_ENCONTRADO")
    error(responder(cliente, "la_fila", "qlf-004", {"orden": ["a", "b", "c", "d"]}), 404, "NO_ENCONTRADO")


# Lección de Pregunta del Manual -----------------------------------------------------------------


def test_cerrar_leccion_deja_el_evento_con_los_aciertos_a_la_primera(cliente, repo):
    hace = AHORA - timedelta(minutes=5)
    repo.respuestas_preguntas += [
        (SERVIDOR_USUARIO, "alterado-p1", "manejo_conflicto", True, hace),
        (SERVIDOR_USUARIO, "m-derechos-01", "gestion_peticiones", False, hace),
        (SERVIDOR_USUARIO, "i-fila-prioritaria", "empatia", True, hace),
        (SERVIDOR_USUARIO, "vieja", "empatia", True, AHORA - timedelta(days=2)),
    ]
    cuerpo = ok(cliente.post("/v1/juegos/pregunta_manual/leccion", json={
        "preguntas": ["alterado-p1", "m-derechos-01", "i-fila-prioritaria", "vieja"], "momento": "calentamiento"}),
        "juego_leccion_resultado")
    assert (cuerpo["aciertos"], cuerpo["total"]) == (2, 3)
    [(_, tipo, datos, _)] = repo.eventos
    assert tipo == "juego_completado"
    assert datos | {"preguntas": None} == {"juego": "pregunta_manual", "momento": "calentamiento", "aciertos": 2, "total": 3,
                                          "habilidades": ["empatia", "gestion_peticiones", "manejo_conflicto"], "preguntas": None}
    assert not repo.dominio  # el motor ya se movió en cada respuesta: aquí no se vuelve a contar
    assert repo.confirmado == 1


def test_leccion_sin_respuestas_no_encontrado(cliente, repo):
    error(cliente.post("/v1/juegos/pregunta_manual/leccion", json={"preguntas": ["alterado-p1"]}), 404, "NO_ENCONTRADO")
    assert not repo.eventos


def test_leccion_valida_la_entrada(cliente):
    error(cliente.post("/v1/juegos/pregunta_manual/leccion", json={"preguntas": []}), 422, "VALIDACION")
    error(cliente.post("/v1/juegos/pregunta_manual/leccion", json={"preguntas": ["a"], "momento": "noche"}), 422, "VALIDACION")


def test_las_rutas_estan_en_openapi():
    rutas = app.openapi()["paths"]
    for ruta in ("/v1/juegos/{juego}/siguiente", "/v1/juegos/que_le_falto/{item_id}/respuesta",
                 "/v1/juegos/termometro/{item_id}/respuesta", "/v1/juegos/la_fila/{item_id}/respuesta",
                 "/v1/juegos/pregunta_manual/leccion"):
        assert ruta in rutas


# Consultas SQL (solo se compilan) ----------------------------------------------------------------


class SesionQueCompila:
    def __init__(self):
        self.sql: list[str] = []

    def execute(self, sentencia, *args):
        self.sql.append(str(sentencia.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": False})))

        class R:
            def all(self):
                return []

            def scalar_one_or_none(self):
                return None

        return R()


def test_las_consultas_del_repositorio_compilan_para_postgres():
    s = SesionQueCompila()
    repo = RepositorioJuegos(s)
    repo.candidatos("la_fila")
    repo.item("la_fila", "fila-001")
    repo.ultima_vez(SERVIDOR_USUARIO, "la_fila")
    repo.guardar_partida(SERVIDOR_USUARIO, "fila-001", "la_fila", None, {"orden": []}, 0, 4, AHORA)
    repo.respuestas_de_leccion(SERVIDOR_USUARIO, ["a"], AHORA)
    sql = "\n".join(s.sql)
    assert "FROM juegos_items" in sql and "juegos_items.estado = %(estado_1)s" in sql
    assert "max(juegos_respuestas.creada)" in sql and "GROUP BY juegos_respuestas.item_id" in sql
    assert "INSERT INTO juegos_respuestas" in sql
    assert "JOIN preguntas ON preguntas.id = respuestas_preguntas.pregunta_id" in sql

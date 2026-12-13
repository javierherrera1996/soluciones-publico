"""Rutas de los juegos de confianza y del pop-up aleatorio (HAC-28 a HAC-32), sin base.

`usuario_actual`, el repositorio, el reloj y el sorteo se reemplazan con `app.dependency_overrides`. Cada salida se
valida contra su schema de `contratos/`. Las consultas reales se prueban en `test_confianza_integracion.py` (con un
Postgres local) y aquí solo se compilan.
"""

import itertools
import random
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql
from test_practica import ADMIN, ADMIN_DEMO, OTRO, USUARIO, cumple, error, ok

from app.auth import usuario_actual
from app.confianza import servicio
from app.confianza.config import ConfigConfianza, config_confianza
from app.confianza.emparejamiento import Jugada
from app.confianza.juegos import RECIBIDOS
from app.confianza.repositorio import EVENTO_POPUP, EVENTO_POPUP_RESPUESTA, FilaDecision, FilaPendiente, RepositorioConfianza
from app.confianza.textos import VERSION_CONSENTIMIENTO
from app.esquemas import Perfil
from app.main import app
from app.routers.confianza import ahora_confianza, azar_confianza, repositorio_confianza

DEMO = Perfil(
    id=UUID("4c3d5e6f-7a8b-4c9d-8e0f-1a2b3c4d5e6f"), correo="usuario.demo@ejemplo.test", nombre="Demo",
    rol="usuario", proveedor="email", es_demo=True, entidad="Secretaría General",
)
SIN_SERVIDOR = Perfil(
    id=UUID("5d4e6f70-8b9c-4dae-9f10-2b3c4d5e6f70"), correo="sofia.mesa@ejemplo.test", nombre="Sofía Mesa",
    rol="usuario", proveedor="google", es_demo=False, entidad=None,
)
# 10:00 en Bogotá del sábado 12 de diciembre.
AHORA = datetime(2026, 12, 12, 15, 0, tzinfo=UTC)
MANANA = AHORA + timedelta(days=1)
ENTIDAD_MOVILIDAD, ENTIDAD_SALUD, ENTIDAD_GENERAL = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
TABLA = {str(r): r // 3 for r in RECIBIDOS}
DECISIONES = {
    "dictador": {"da": 4},
    "ultimatum": {"oferta": 5, "minimo_aceptable": 3},
    "confianza": {"envia": 6, "devuelve": TABLA},
    "bienes_publicos": {"aporta": 6},
}


# Repositorio en memoria, con los mismos métodos que RepositorioConfianza ---------------------------


@dataclass
class Srv:
    id: UUID
    entidad_id: UUID | None = None
    sintetico: bool = False
    pop_up_asignado: bool | None = None
    pop_up_sorteado: datetime | None = None


@dataclass
class Dec:
    id: int
    servidor_id: UUID
    ronda: str
    juego: str
    decision: dict
    creado: datetime
    sintetico: bool = False


@dataclass
class Res:
    contrapartes: list[int]
    fichas: int
    detalle: dict
    creado: datetime


@dataclass
class RepoFalso:
    servidores: dict[UUID, Srv] = field(default_factory=dict)
    perfiles: dict[UUID, tuple[UUID | None, bool]] = field(default_factory=dict)  # perfil -> (servidor, es_demo)
    consentimientos: dict[UUID, str] = field(default_factory=dict)
    decisiones: list[Dec] = field(default_factory=list)
    resultados: dict[int, Res] = field(default_factory=dict)
    eventos: list[tuple[UUID, str, dict, datetime]] = field(default_factory=list)
    inicios: list[tuple[UUID, str, datetime]] = field(default_factory=list)
    confirmaciones: int = 0
    _ids: Any = field(default_factory=lambda: itertools.count(1))

    # Preparar datos
    def persona(self, perfil: Perfil, entidad: UUID | None = None) -> UUID:
        servidor = Srv(uuid.uuid4(), entidad)
        self.servidores[servidor.id] = servidor
        self.perfiles[perfil.id] = (servidor.id, perfil.es_demo)
        return servidor.id

    def sintetico(self, entidad: UUID | None = None) -> UUID:
        servidor = Srv(uuid.uuid4(), entidad, sintetico=True)
        self.servidores[servidor.id] = servidor
        return servidor.id

    def decision(self, servidor_id: UUID, juego: str, decision: dict, creado: datetime, ronda: str = "base",
                 sintetico: bool = False) -> int:
        id_ = next(self._ids)
        self.decisiones.append(Dec(id_, servidor_id, ronda, juego, decision, creado, sintetico))
        return id_

    def eventos_de(self, tipo: str) -> list[tuple[UUID, dict]]:
        return [(p, d) for p, t, d, _ in self.eventos if t == tipo]

    # Mismos métodos que RepositorioConfianza
    def servidor_de(self, perfil_id: UUID, bloquear: bool = False) -> UUID | None:
        return self.perfiles.get(perfil_id, (None, False))[0]

    def crear_servidor(self, perfil_id: UUID, alias: str) -> UUID:
        servidor = Srv(uuid.uuid4())
        self.servidores[servidor.id] = servidor
        self.perfiles[perfil_id] = (servidor.id, self.perfiles.get(perfil_id, (None, False))[1])
        return servidor.id

    def perfil_de(self, servidor_id: UUID) -> UUID | None:
        return next((p for p, (s, _) in self.perfiles.items() if s == servidor_id), None)

    def consentimiento(self, servidor_id: UUID) -> str | None:
        return self.consentimientos.get(servidor_id)

    def guardar_consentimiento(self, servidor_id: UUID, version: str, ahora: datetime) -> None:
        self.consentimientos[servidor_id] = version

    def decisiones_de(self, servidor_id: UUID) -> list[FilaDecision]:
        filas = []
        for d in sorted((d for d in self.decisiones if d.servidor_id == servidor_id), key=lambda d: (d.creado, d.id)):
            r = self.resultados.get(d.id)
            filas.append(FilaDecision(d.id, d.ronda, d.juego, d.decision, d.creado,
                                      *((r.fichas, r.detalle, r.contrapartes, r.creado) if r else ())))
        return filas

    def crear_decision(self, servidor_id, ronda, juego, decision, ahora) -> int | None:
        if any(d.servidor_id == servidor_id and d.ronda == ronda and d.juego == juego for d in self.decisiones):
            return None
        return self.decision(servidor_id, juego, decision, ahora, ronda)

    def reemplazar_decision(self, decision_id: int, decision: dict, ahora: datetime) -> None:
        self.resultados.pop(decision_id, None)
        d = next(d for d in self.decisiones if d.id == decision_id)
        d.decision, d.creado = decision, ahora

    def _es_demo(self, servidor_id: UUID) -> bool:
        return any(s == servidor_id and demo for s, demo in self.perfiles.values())

    def jugadas(self, juego: str) -> list[Jugada]:
        return [
            Jugada(d.id, d.servidor_id, self.servidores[d.servidor_id].entidad_id, d.ronda, d.juego, d.decision,
                   d.sintetico or self.servidores[d.servidor_id].sintetico, pagada=d.id in self.resultados,
                   es_demo=self._es_demo(d.servidor_id), creado=d.creado)
            for d in self.decisiones
            if d.juego == juego
        ]

    def pendientes(self) -> list[FilaPendiente]:
        return [
            FilaPendiente(d.id, d.juego, d.creado, self._es_demo(d.servidor_id))
            for d in sorted(self.decisiones, key=lambda d: (d.creado, d.id))
            if not d.sintetico and not self.servidores[d.servidor_id].sintetico and d.id not in self.resultados
        ]

    def guardar_resultado(self, decision_id, contrapartes, fichas, detalle, ahora) -> bool:
        if decision_id in self.resultados:
            return False
        self.resultados[decision_id] = Res(contrapartes, fichas, detalle, ahora)
        return True

    def registrar_evento(self, perfil_id, tipo, datos, creado) -> None:
        self.eventos.append((perfil_id, tipo, datos, creado))

    def popup_mostrado_desde(self, perfil_id: UUID, desde: datetime) -> bool:
        return any(p == perfil_id and t == EVENTO_POPUP and c >= desde for p, t, _, c in self.eventos)

    def sorteo(self, servidor_id: UUID) -> bool | None:
        return self.servidores[servidor_id].pop_up_asignado

    def guardar_sorteo(self, servidor_id: UUID, asignado: bool, ahora: datetime) -> bool:
        s = self.servidores[servidor_id]
        if s.pop_up_asignado is None:
            s.pop_up_asignado, s.pop_up_sorteado = asignado, ahora
        return s.pop_up_asignado

    def crear_inicio(self, servidor_id: UUID, origen: str, ahora: datetime) -> None:
        self.inicios.append((servidor_id, origen, ahora))

    def confirmar(self) -> None:
        self.confirmaciones += 1


def test_el_repositorio_falso_tiene_los_metodos_del_real():
    reales = {n for n in vars(RepositorioConfianza) if not n.startswith("_")}
    assert reales <= set(dir(RepoFalso))


@dataclass
class Contexto:
    perfil: Perfil = field(default_factory=lambda: USUARIO)
    ahora: datetime = AHORA
    azar: float = 0.1  # < 0,5: le toca la invitación
    cfg: ConfigConfianza = field(default_factory=lambda: ConfigConfianza(popup_probabilidad=0.5, confianza_activa=True))
    sorteos: int = 0


@pytest.fixture
def repo() -> RepoFalso:
    return RepoFalso()


@pytest.fixture
def ctx() -> Contexto:
    return Contexto()


@pytest.fixture
def cliente(repo, ctx) -> TestClient:
    def azar():
        def tirar() -> float:
            ctx.sorteos += 1
            return ctx.azar
        return tirar

    app.dependency_overrides[usuario_actual] = lambda: ctx.perfil
    app.dependency_overrides[repositorio_confianza] = lambda: repo
    app.dependency_overrides[ahora_confianza] = lambda: ctx.ahora
    app.dependency_overrides[azar_confianza] = azar
    app.dependency_overrides[config_confianza] = lambda: ctx.cfg
    yield TestClient(app)
    app.dependency_overrides.clear()


def aceptar(cliente: TestClient) -> dict:
    return ok(cliente.post("/v1/confianza/consentimiento", json={"version": VERSION_CONSENTIMIENTO}), "confianza_estado")


def jugar(cliente: TestClient, juego: str, ronda: str = "base", decision: dict | None = None) -> dict:
    cuerpo = {"ronda": ronda, "juego": juego, "decision": decision or DECISIONES[juego]}
    cumple("confianza_decision", cuerpo)
    return ok(cliente.post("/v1/confianza/decisiones", json=cuerpo), "confianza_decision_guardada")


def estado(cliente: TestClient) -> dict:
    return ok(cliente.get("/v1/confianza/estado"), "confianza_estado")


def resultados(cliente: TestClient) -> dict:
    return ok(cliente.get("/v1/confianza/resultados"), "confianza_resultados")


def sinteticos(repo: RepoFalso, n: int = 3, entidad: UUID = ENTIDAD_SALUD, ronda: str = "base") -> None:
    """n jugadores sintéticos con los cuatro juegos decididos."""
    for _ in range(n):
        s = repo.sintetico(entidad)
        for juego, decision in DECISIONES.items():
            repo.decision(s, juego, decision, AHORA - timedelta(days=30), ronda, sintetico=True)


# Permisos -----------------------------------------------------------------------------------------

RUTAS = [
    ("get", "/v1/confianza/estado", None),
    ("post", "/v1/confianza/consentimiento", {"version": VERSION_CONSENTIMIENTO}),
    ("post", "/v1/confianza/decisiones", {"ronda": "base", "juego": "dictador", "decision": {"da": 1}}),
    ("get", "/v1/confianza/resultados", None),
    ("get", "/v1/confianza/popup", None),
    ("post", "/v1/confianza/popup/visto", None),
    ("post", "/v1/confianza/popup/respuesta", {"acepto": True}),
    ("post", "/v1/practica/inicio", {"origen": "boton_normal"}),
]


@pytest.mark.parametrize("metodo, ruta, cuerpo", RUTAS)
@pytest.mark.parametrize("perfil", [ADMIN, ADMIN_DEMO])
def test_el_admin_no_juega(cliente, ctx, repo, metodo, ruta, cuerpo, perfil):
    ctx.perfil = perfil
    error(getattr(cliente, metodo)(ruta, **({"json": cuerpo} if cuerpo else {})), 403, "SIN_PERMISO")
    assert repo.confirmaciones == 0


@pytest.mark.parametrize("metodo, ruta, cuerpo", RUTAS)
def test_sin_token_401(metodo, ruta, cuerpo):
    app.dependency_overrides.clear()
    r = getattr(TestClient(app), metodo)(ruta, **({"json": cuerpo} if cuerpo else {}))
    error(r, 401, "NO_AUTENTICADO")


def test_la_cuenta_demo_si_juega(cliente, ctx, repo):
    ctx.perfil = DEMO
    repo.persona(DEMO, ENTIDAD_GENERAL)
    aceptar(cliente)
    assert jugar(cliente, "dictador")["resultado"] is not None


def test_apagado_responde_no_disponible_pero_el_popup_sigue(cliente, ctx, repo):
    repo.persona(USUARIO, ENTIDAD_MOVILIDAD)
    ctx.cfg = ConfigConfianza(confianza_activa=False)
    for metodo, ruta, cuerpo in RUTAS[:4]:
        error(getattr(cliente, metodo)(ruta, **({"json": cuerpo} if cuerpo else {})), 503, "NO_DISPONIBLE")
    ok(cliente.get("/v1/confianza/popup"), "confianza_popup")
    assert cliente.post("/v1/practica/inicio", json={"origen": "boton_normal"}).status_code == 204


# Consentimiento -----------------------------------------------------------------------------------


def test_consentimiento_antes_del_primer_juego(cliente, repo):
    servidor = repo.persona(USUARIO, ENTIDAD_MOVILIDAD)
    nuevo = estado(cliente)
    assert nuevo["consentimiento"]["aceptado"] is False
    texto = nuevo["consentimiento"]["texto"]
    assert texto["version"] == VERSION_CONSENTIMIENTO
    contenido = " ".join([texto["introduccion"], *(f"{p['titulo']} {p['texto']}" for p in texto["puntos"])])
    for idea in ("No es una evaluación", "voluntario", "No jugar no rompe tu racha", "anónimo", "Al azar",
                 "jugadores sintéticos", "10 personas o más"):
        assert idea.lower() in contenido.lower(), idea
    assert nuevo["ronda_disponible"] == "base" and nuevo["hechos"] == []

    r = cliente.post("/v1/confianza/decisiones", json={"ronda": "base", "juego": "dictador", "decision": {"da": 1}})
    error(r, 403, "SIN_PERMISO")
    assert repo.decisiones == []

    error(cliente.post("/v1/confianza/consentimiento", json={"version": "2020-01-01"}), 422, "VALIDACION")
    aceptado = aceptar(cliente)
    assert aceptado["consentimiento"] == nuevo["consentimiento"] | {
        "aceptado": True, "version_aceptada": VERSION_CONSENTIMIENTO}
    assert repo.consentimientos == {servidor: VERSION_CONSENTIMIENTO}


def test_una_version_vieja_del_consentimiento_pide_aceptar_otra_vez(cliente, repo):
    servidor = repo.persona(USUARIO, ENTIDAD_MOVILIDAD)
    repo.consentimientos[servidor] = "2026-11-01"
    cuerpo = estado(cliente)["consentimiento"]
    assert cuerpo["aceptado"] is False and cuerpo["version_aceptada"] == "2026-11-01"
    r = cliente.post("/v1/confianza/decisiones", json={"ronda": "base", "juego": "dictador", "decision": {"da": 1}})
    error(r, 403, "SIN_PERMISO")


def test_sin_servidor_lo_crea_al_aceptar(cliente, ctx, repo):
    ctx.perfil = SIN_SERVIDOR
    assert estado(cliente)["consentimiento"]["aceptado"] is False  # leer no crea nada
    assert repo.servidores == {}
    aceptar(cliente)
    assert repo.servidor_de(SIN_SERVIDOR.id) in repo.consentimientos


# Decisiones ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"ronda": "base", "juego": "dictador", "decision": {"da": 11}},
        {"ronda": "base", "juego": "dictador", "decision": {"oferta": 3}},
        {"ronda": "base", "juego": "confianza", "decision": {"envia": 3, "devuelve": {"3": 1}}},
        {"ronda": "base", "juego": "confianza", "decision": {"envia": 3, "devuelve": TABLA | {"6": 7}}},
        {"ronda": "base", "juego": "ajedrez", "decision": {"da": 1}},
        {"ronda": "semana12", "juego": "dictador", "decision": {"da": 1}},
        {"ronda": "base", "juego": "dictador", "decision": {"da": 1}, "rol": "ambos"},
    ],
)
def test_decision_invalida(cliente, repo, cuerpo):
    repo.persona(USUARIO, ENTIDAD_MOVILIDAD)
    aceptar(cliente)
    error(cliente.post("/v1/confianza/decisiones", json=cuerpo), 422, "VALIDACION")
    assert repo.decisiones == []


def test_guardar_los_cuatro_juegos_y_el_resultado_llega_manana(cliente, ctx, repo):
    servidor = repo.persona(USUARIO, ENTIDAD_MOVILIDAD)
    sinteticos(repo)
    aceptar(cliente)
    for juego in DECISIONES:
        guardada = jugar(cliente, juego)
        assert guardada["resultado"] is None
        assert guardada["resultado_desde"] == "2026-12-13"
        assert guardada["decision"] == DECISIONES[juego]
    hoy = estado(cliente)
    assert hoy["ronda_disponible"] is None  # la base quedó completa
    assert hoy["rondas"][0]["estado"] == "completa" and hoy["rondas"][0]["abre"] == "2026-12-12"
    assert hoy["rondas"][1] | {"juegos": []} == {"ronda": "semana4", "nombre": "Semana 4", "estado": "proxima",
                                                  "abre": "2027-01-09", "juegos": []}
    assert hoy["resultados_listos"] == 0 and repo.resultados == {}

    pendientes = resultados(cliente)
    assert pendientes["resultados"] == [] and pendientes["fichas_totales"] == 0
    assert [p["juego"] for p in pendientes["pendientes"]] == list(DECISIONES)
    assert {p["listo_desde"] for p in pendientes["pendientes"]} == {"2026-12-13"}

    ctx.ahora = MANANA
    listos = resultados(cliente)
    assert listos["pendientes"] == []
    assert [r["juego"] for r in listos["resultados"]] == list(DECISIONES)
    assert all(r["contraparte"] == "sintetico" for r in listos["resultados"])
    assert listos["fichas_totales"] == sum(r["fichas"] for r in listos["resultados"]) == listos["xp_bonus"]
    # Mismas decisiones de un lado y del otro: dictador 6 + 4, ultimátum 5 + 5 (las dos aceptadas).
    fichas = {r["juego"]: r["fichas"] for r in listos["resultados"]}
    assert fichas["dictador"] == 10 and fichas["ultimatum"] == 10
    assert listos["resultados"][0]["explicacion"] == "Diste 4 fichas y te quedaste con 6. Tu colega te dio 4 fichas."

    # El bonus de XP: un evento por juego, que la liga y el motor no cuentan.
    eventos = repo.eventos_de("fichas_confianza")
    assert [d["juego"] for _, d in eventos] == list(DECISIONES)
    assert all(p == USUARIO.id and d["xp"] == d["fichas"] for p, d in eventos)
    assert sum(d["xp"] for _, d in eventos) == listos["xp_bonus"]
    assert estado(cliente)["resultados_listos"] == 4
    assert {d.servidor_id for d in repo.decisiones if not d.sintetico} == {servidor}


def test_un_juego_se_decide_una_vez_por_ronda(cliente, repo):
    repo.persona(USUARIO, ENTIDAD_MOVILIDAD)
    aceptar(cliente)
    primera = jugar(cliente, "dictador", decision={"da": 2})
    otra_vez = jugar(cliente, "dictador", decision={"da": 9})
    assert otra_vez == primera and otra_vez["decision"] == {"da": 2}
    assert len(repo.decisiones) == 1


def test_solo_la_ronda_abierta(cliente, ctx, repo):
    repo.persona(USUARIO, ENTIDAD_MOVILIDAD)
    aceptar(cliente)
    r = cliente.post("/v1/confianza/decisiones", json={"ronda": "semana4", "juego": "dictador", "decision": {"da": 1}})
    error(r, 422, "VALIDACION")
    for juego in DECISIONES:
        jugar(cliente, juego)
    ctx.ahora = AHORA + timedelta(days=28)
    assert estado(cliente)["ronda_disponible"] == "semana4"
    jugar(cliente, "dictador", ronda="semana4")
    ctx.ahora = AHORA + timedelta(days=56)
    hoy = estado(cliente)
    assert hoy["ronda_disponible"] == "semana8"
    assert [r["estado"] for r in hoy["rondas"]] == ["completa", "cerrada", "abierta"]
    assert hoy["pendientes"] == list(DECISIONES) and hoy["hechos"] == []


def test_la_demo_juega_cualquier_ronda_repite_y_ve_su_resultado_al_instante(cliente, ctx, repo):
    ctx.perfil = DEMO
    repo.persona(DEMO, ENTIDAD_GENERAL)
    sinteticos(repo, ronda="semana8")
    aceptar(cliente)
    assert [r["estado"] for r in estado(cliente)["rondas"]] == ["abierta"] * 3
    guardada = jugar(cliente, "confianza", ronda="semana8")
    assert guardada["resultado_desde"] == "2026-12-12"
    resultado = guardada["resultado"]
    assert resultado["ronda"] == "semana8" and resultado["contraparte"] == "sintetico"
    assert resultado["detalle"]["como_quien_envia"]["llego_triplicado"] == 18

    otra_vez = jugar(cliente, "confianza", ronda="semana8", decision={"envia": 0, "devuelve": TABLA})
    assert otra_vez["decision"]["envia"] == 0
    assert otra_vez["resultado"]["detalle"]["como_quien_envia"]["enviaste"] == 0
    assert len([d for d in repo.decisiones if not d.sintetico]) == 1
    assert len(repo.eventos_de("fichas_confianza")) == 2  # un bonus por cada vez que jugó


def test_sin_nadie_con_quien_jugar_usa_un_sintetico_de_respaldo(cliente, ctx, repo):
    ctx.perfil = DEMO
    repo.persona(DEMO, ENTIDAD_GENERAL)
    aceptar(cliente)
    resultado = jugar(cliente, "bienes_publicos")["resultado"]
    assert resultado["contraparte"] == "sintetico"
    assert len(resultado["detalle"]["aportes_otros"]) == 3
    assert repo.resultados[repo.decisiones[0].id].contrapartes == []  # no hay decisiones guardadas de esos sintéticos


# Emparejamiento entre colegas -----------------------------------------------------------------------


def test_colegas_de_otra_entidad_se_emparejan_en_los_dos_sentidos(cliente, ctx, repo):
    laura = repo.persona(USUARIO, ENTIDAD_MOVILIDAD)
    pedro = repo.persona(OTRO, ENTIDAD_SALUD)
    colega_misma_entidad = repo.persona(SIN_SERVIDOR, ENTIDAD_MOVILIDAD)
    sinteticos(repo)
    ayer = AHORA - timedelta(days=1)
    for servidor in (laura, pedro, colega_misma_entidad):
        repo.consentimientos[servidor] = VERSION_CONSENTIMIENTO
    d_laura = repo.decision(laura, "dictador", {"da": 7}, ayer)
    d_pedro = repo.decision(pedro, "dictador", {"da": 2}, ayer)
    repo.decision(colega_misma_entidad, "dictador", {"da": 10}, ayer)

    r = resultados(cliente)["resultados"][0]
    assert r["contraparte"] == "colega"
    assert r["detalle"] == {"como_quien_da": {"diste": 7, "te_quedaste": 3}, "como_quien_recibe": {"recibiste": 2}}
    # Pedro también quedó pagado, con la decisión de Laura, aunque no ha abierto la app.
    assert repo.resultados[d_laura].contrapartes == [d_pedro]
    assert repo.resultados[d_pedro].contrapartes == [d_laura]
    assert repo.resultados[d_pedro].detalle["como_quien_recibe"] == {"recibiste": 7}
    assert {p for p, _ in repo.eventos_de("fichas_confianza")} == {USUARIO.id, OTRO.id}

    ctx.perfil = OTRO
    assert resultados(cliente)["resultados"][0]["fichas"] == 8 + 7


def test_decisiones_de_hoy_esperan_a_manana_aunque_haya_colegas(cliente, repo):
    laura = repo.persona(USUARIO, ENTIDAD_MOVILIDAD)
    pedro = repo.persona(OTRO, ENTIDAD_SALUD)
    repo.decision(laura, "dictador", {"da": 7}, AHORA - timedelta(hours=2))
    repo.decision(pedro, "dictador", {"da": 2}, AHORA - timedelta(days=1))
    assert resultados(cliente)["resultados"] == []
    assert repo.resultados == {}


def test_la_demo_no_le_cambia_el_resultado_a_nadie(cliente, ctx, repo):
    pedro = repo.persona(OTRO, ENTIDAD_SALUD)
    d_pedro = repo.decision(pedro, "dictador", {"da": 2}, AHORA - timedelta(days=1))
    ctx.perfil = DEMO
    repo.persona(DEMO, ENTIDAD_GENERAL)
    aceptar(cliente)
    jugar(cliente, "dictador")
    assert d_pedro not in repo.resultados  # Pedro espera a un colega real o a su turno
    ctx.perfil = OTRO
    assert resultados(cliente)["resultados"][0]["contraparte"] == "sintetico"
    assert repo.resultados[d_pedro].contrapartes == []  # la demo no cuenta: respaldo sintético


def test_pagar_es_idempotente(cliente, ctx, repo):
    repo.persona(USUARIO, ENTIDAD_MOVILIDAD)
    sinteticos(repo)
    aceptar(cliente)
    jugar(cliente, "ultimatum")
    ctx.ahora = MANANA
    primera = resultados(cliente)
    for _ in range(3):
        assert resultados(cliente) == primera
        estado(cliente)
    assert len(repo.resultados) == 1 and len(repo.eventos_de("fichas_confianza")) == 1


def test_el_cron_paga_lo_que_esta_listo(cliente, ctx, repo, monkeypatch):
    from app.config import config

    laura = repo.persona(USUARIO, ENTIDAD_MOVILIDAD)
    pedro = repo.persona(OTRO, ENTIDAD_SALUD)
    sinteticos(repo)
    repo.decision(laura, "bienes_publicos", {"aporta": 5}, AHORA - timedelta(days=1))
    repo.decision(pedro, "bienes_publicos", {"aporta": 5}, AHORA - timedelta(days=1))
    repo.decision(pedro, "dictador", {"da": 5}, AHORA)  # de hoy: espera

    monkeypatch.setenv("CRON_SECRETO", "secreto-de-prueba")
    config.cache_clear()
    try:
        error(cliente.post("/v1/interno/confianza/emparejar"), 401, "NO_AUTENTICADO")
        r = cliente.post("/v1/interno/confianza/emparejar", headers={"X-Cron-Secreto": "secreto-de-prueba"})
        assert r.status_code == 200 and r.json() == {"resultados": 2}
        assert cliente.post("/v1/interno/confianza/emparejar",
                            headers={"X-Cron-Secreto": "secreto-de-prueba"}).json() == {"resultados": 0}
    finally:
        config.cache_clear()
    grupo = {repo.resultados[d.id].detalle["contraparte"] for d in repo.decisiones if d.id in repo.resultados}
    assert grupo == {"mixto"}  # 2 colegas y 2 sintéticos


# Pop-up aleatorio (D17) ---------------------------------------------------------------------------


def test_el_sorteo_es_una_sola_vez(cliente, ctx, repo):
    servidor = repo.persona(USUARIO, ENTIDAD_MOVILIDAD)
    assert ok(cliente.get("/v1/confianza/popup"), "confianza_popup") == {"mostrar": True}
    s = repo.servidores[servidor]
    assert s.pop_up_asignado is True and s.pop_up_sorteado == AHORA
    ctx.azar = 0.9  # aunque el azar cambie, no se vuelve a sortear
    ctx.ahora = MANANA
    assert ok(cliente.get("/v1/confianza/popup"), "confianza_popup") == {"mostrar": True}
    assert ctx.sorteos == 1 and s.pop_up_asignado is True and s.pop_up_sorteado == AHORA


def test_a_quien_no_le_toco_nunca_le_sale(cliente, ctx, repo):
    servidor = repo.persona(USUARIO, ENTIDAD_MOVILIDAD)
    ctx.azar = 0.5  # no es < 0,5
    assert ok(cliente.get("/v1/confianza/popup"), "confianza_popup") == {"mostrar": False}
    assert repo.servidores[servidor].pop_up_asignado is False


@pytest.mark.parametrize("probabilidad, azar, z", [(0.0, 0.0, False), (1.0, 0.999, True), (0.3, 0.29, True),
                                                  (0.3, 0.31, False)])
def test_la_probabilidad_sale_de_la_configuracion(cliente, ctx, repo, probabilidad, azar, z):
    servidor = repo.persona(USUARIO, ENTIDAD_MOVILIDAD)
    ctx.cfg, ctx.azar = ConfigConfianza(popup_probabilidad=probabilidad), azar
    cliente.get("/v1/confianza/popup")
    assert repo.servidores[servidor].pop_up_asignado is z


def test_el_sorteo_reparte_cerca_de_la_mitad():
    tiradas = random.Random(2026)
    repo = RepoFalso()
    zs = [servicio.sortear(repo, repo.sintetico(), USUARIO, ConfigConfianza(), tiradas.random, AHORA)
          for _ in range(2000)]
    assert 0.46 < sum(zs) / len(zs) < 0.54


def test_maximo_una_vez_al_dia(cliente, ctx, repo):
    repo.persona(USUARIO, ENTIDAD_MOVILIDAD)
    assert cliente.get("/v1/confianza/popup").json() == {"mostrar": True}
    assert cliente.post("/v1/confianza/popup/visto").status_code == 204
    assert cliente.get("/v1/confianza/popup").json() == {"mostrar": False}
    ctx.ahora = AHORA.replace(hour=23)  # 18:00 en Bogotá, mismo día
    assert cliente.get("/v1/confianza/popup").json() == {"mostrar": False}
    ctx.ahora = datetime(2026, 12, 13, 5, 0, tzinfo=UTC)  # 00:00 del 13 en Bogotá
    assert cliente.get("/v1/confianza/popup").json() == {"mostrar": True}
    vistos = repo.eventos_de(EVENTO_POPUP)
    assert vistos == [(USUARIO.id, {"pop_up_asignado": True})]


def test_la_demo_siempre_ve_la_invitacion(cliente, ctx, repo):
    ctx.perfil = DEMO
    servidor = repo.persona(DEMO, ENTIDAD_GENERAL)
    ctx.azar = 0.99
    for _ in range(2):
        assert cliente.get("/v1/confianza/popup").json() == {"mostrar": True}
        assert cliente.post("/v1/confianza/popup/visto").status_code == 204
    assert repo.servidores[servidor].pop_up_asignado is True  # Z = 1, fuera del análisis


def test_el_popup_sortea_aunque_no_tenga_servidor(cliente, ctx, repo):
    ctx.perfil = SIN_SERVIDOR
    cliente.get("/v1/confianza/popup")
    assert repo.servidores[repo.servidor_de(SIN_SERVIDOR.id)].pop_up_asignado is True


def test_no_sale_el_dia_que_deja_una_ronda_de_confianza_a_medias(cliente, ctx, repo):
    servidor = repo.persona(USUARIO, ENTIDAD_MOVILIDAD)
    repo.decision(servidor, "dictador", {"da": 3}, AHORA - timedelta(hours=1))
    assert cliente.get("/v1/confianza/popup").json() == {"mostrar": False}
    assert repo.servidores[servidor].pop_up_asignado is True  # la asignación no cambia
    ctx.ahora = MANANA  # al otro día, aunque la ronda siga a medias, ya puede salir
    assert cliente.get("/v1/confianza/popup").json() == {"mostrar": True}


def test_si_termino_la_ronda_hoy_puede_salir(cliente, repo):
    servidor = repo.persona(USUARIO, ENTIDAD_MOVILIDAD)
    for juego, decision in DECISIONES.items():
        repo.decision(servidor, juego, decision, AHORA - timedelta(hours=1))
    assert cliente.get("/v1/confianza/popup").json() == {"mostrar": True}


def test_tampoco_a_la_demo_mientras_juega_una_ronda(cliente, ctx, repo):
    ctx.perfil = DEMO
    servidor = repo.persona(DEMO, ENTIDAD_GENERAL)
    repo.decision(servidor, "confianza", DECISIONES["confianza"], AHORA, ronda="semana4")
    assert cliente.get("/v1/confianza/popup").json() == {"mostrar": False}


@pytest.mark.parametrize("acepto", [True, False])
def test_la_respuesta_a_la_invitacion_queda_aparte(cliente, repo, acepto):
    repo.persona(USUARIO, ENTIDAD_MOVILIDAD)
    cliente.get("/v1/confianza/popup")
    assert cliente.post("/v1/confianza/popup/visto").status_code == 204
    cuerpo = cumple("confianza_popup_respuesta", {"acepto": acepto})
    r = cliente.post("/v1/confianza/popup/respuesta", json=cuerpo)
    assert r.status_code == 204 and r.content == b""
    # Asignación (servidores), exposición, aceptación y práctica (inicios_practica) quedan por separado.
    assert [t for _, t, _, _ in repo.eventos] == [EVENTO_POPUP, EVENTO_POPUP_RESPUESTA]
    assert repo.eventos_de(EVENTO_POPUP_RESPUESTA) == [(USUARIO.id, {"acepto": acepto})]
    assert repo.inicios == []


@pytest.mark.parametrize("cuerpo", [{}, {"acepto": "si"}, {"acepto": 1}, {"acepto": True, "origen": "popup_random"}])
def test_respuesta_invalida(cliente, repo, cuerpo):
    repo.persona(USUARIO, ENTIDAD_MOVILIDAD)
    error(cliente.post("/v1/confianza/popup/respuesta", json=cuerpo), 422, "VALIDACION")
    assert repo.eventos == []


# Inicio de práctica ---------------------------------------------------------------------------------


@pytest.mark.parametrize("origen", ["popup_random", "boton_normal"])
def test_inicio_de_practica(cliente, repo, origen):
    servidor = repo.persona(USUARIO, ENTIDAD_MOVILIDAD)
    cuerpo = cumple("confianza_inicio_practica", {"origen": origen})
    r = cliente.post("/v1/practica/inicio", json=cuerpo)
    assert r.status_code == 204 and r.content == b""
    assert repo.inicios == [(servidor, origen, AHORA)]


@pytest.mark.parametrize("cuerpo", [{"origen": "correo"}, {}, {"origen": "boton_normal", "extra": 1}])
def test_inicio_de_practica_invalido(cliente, repo, cuerpo):
    repo.persona(USUARIO, ENTIDAD_MOVILIDAD)
    error(cliente.post("/v1/practica/inicio", json=cuerpo), 422, "VALIDACION")
    assert repo.inicios == []


# Consultas SQL (sin base: solo que compilen para PostgreSQL) ---------------------------------------


class SesionQueCompila:
    """Compila cada sentencia para PostgreSQL y devuelve vacío. Las consultas reales corren en la integración."""

    def __init__(self):
        self.sql: list[str] = []

    def execute(self, sentencia, *args, **kwargs):
        self.sql.append(str(sentencia.compile(dialect=postgresql.dialect())))
        return self

    def all(self):
        return []

    def scalar(self):
        return False

    def scalar_one_or_none(self):
        return None

    def commit(self):
        pass


def test_las_consultas_compilan():
    sesion = SesionQueCompila()
    repo = RepositorioConfianza(sesion)
    servidor = uuid.uuid4()
    repo.servidor_de(USUARIO.id, bloquear=True)
    repo.perfil_de(servidor)
    repo.consentimiento(servidor)
    repo.guardar_consentimiento(servidor, VERSION_CONSENTIMIENTO, AHORA)
    repo.decisiones_de(servidor)
    repo.crear_decision(servidor, "base", "dictador", {"da": 1}, AHORA)
    repo.reemplazar_decision(1, {"da": 2}, AHORA)
    repo.jugadas("dictador")
    repo.pendientes()
    repo.guardar_resultado(1, [2], 9, {"contraparte": "colega"}, AHORA)
    repo.registrar_evento(USUARIO.id, "fichas_confianza", {"fichas": 9}, AHORA)
    repo.popup_mostrado_desde(USUARIO.id, AHORA)
    repo.sorteo(servidor)
    repo.guardar_sorteo(servidor, True, AHORA)
    repo.crear_inicio(servidor, "popup_random", AHORA)
    sql = "\n".join(sesion.sql)
    assert "ON CONFLICT ON CONSTRAINT decisiones_confianza_servidor_id_ronda_juego_key DO NOTHING" in sql
    assert "ON CONFLICT (decision_id) DO NOTHING" in sql
    assert "servidores.pop_up_asignado IS NULL" in sql
    assert "FOR UPDATE" in sql

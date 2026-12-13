"""Rutas del hábito: GET /v1/gamificacion, GET /v1/liga, PATCH /v1/liga/preferencia y POST /v1/pausa.

Sin base: `usuario_actual`, el repositorio y el reloj se reemplazan con `app.dependency_overrides`. Cada salida se
valida contra su schema de `contratos/`. Las consultas SQL reales se prueban en `test_gamificacion_integracion.py`.
"""

import uuid
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql
from test_practica import ADMIN, OTRO, SERVIDOR_OTRO, SERVIDOR_USUARIO, SIN_SERVIDOR, USUARIO, error, ok

from app.auth import usuario_actual
from app.gamificacion.liga import TAMANO_GRUPO, Sintetico
from app.gamificacion.reglas import TIPOS_EVENTO, Actividad, actividad_de_evento
from app.gamificacion.repositorio import FilaLiga, Miembro, RepositorioGamificacion, repositorio_gamificacion
from app.gamificacion.servicio import ahora_utc
from app.main import app

AHORA = datetime(2026, 12, 12, 15, 0, tzinfo=UTC)  # sábado 12 a las 10:00 a. m. en Bogotá
LUNES = date(2026, 12, 7)


@dataclass
class EventoGuardado:
    perfil_id: UUID
    tipo: str
    datos: dict[str, Any]
    creado: datetime


@dataclass
class RepoGamificacionFalso:
    """Los mismos métodos de RepositorioGamificacion, en memoria."""

    servidores: dict[UUID, UUID | None] = field(
        default_factory=lambda: {USUARIO.id: SERVIDOR_USUARIO, OTRO.id: SERVIDOR_OTRO, SIN_SERVIDOR.id: None}
    )
    alias: dict[UUID, str] = field(default_factory=lambda: {SERVIDOR_USUARIO: "Laura", SERVIDOR_OTRO: "Pedro"})
    eventos: list[EventoGuardado] = field(default_factory=list)
    casos: list[tuple[UUID, datetime]] = field(default_factory=list)
    juego: dict[UUID, tuple] = field(default_factory=dict)
    preferencias: dict[UUID, bool] = field(default_factory=dict)
    liga: dict[tuple[date, UUID], FilaLiga] = field(default_factory=dict)
    lista_sinteticos: list[Sintetico] = field(default_factory=list)
    respuestas_encuesta: list[tuple] = field(default_factory=list)
    confirmaciones: int = 0

    def servidor_de(self, perfil_id: UUID, bloquear: bool = False) -> UUID | None:
        return self.servidores.get(perfil_id)

    def crear_servidor(self, perfil_id: UUID, alias: str) -> UUID:
        nuevo = uuid.uuid4()
        self.servidores[perfil_id], self.alias[nuevo] = nuevo, alias
        return nuevo

    def actividades(self, servidor_ids, desde=None, hasta=None) -> dict[UUID, list[Actividad]]:
        ids = set(servidor_ids)
        salida: dict[UUID, list[Actividad]] = {}
        dentro = lambda t: (desde is None or t >= desde) and (hasta is None or t < hasta)  # noqa: E731
        for e in self.eventos:
            s = self.servidores.get(e.perfil_id)
            if s in ids and e.tipo in TIPOS_EVENTO and dentro(e.creado):
                a = actividad_de_evento(e.tipo, e.datos, e.creado)
                if a:
                    salida.setdefault(s, []).append(a)
        for s, creado in self.casos:
            if s in ids and dentro(creado):
                salida.setdefault(s, []).append(Actividad("caso", creado))
        return salida

    def registrar_evento(self, perfil_id, tipo, datos, creado) -> None:
        self.eventos.append(EventoGuardado(perfil_id, tipo, datos, creado))

    def sincronizar_juego(self, servidor_id, racha, ultima_practica, xp_total, xp_semana) -> bool:
        nuevo = (racha, ultima_practica, xp_total, xp_semana)
        cambio = self.juego.get(servidor_id) != nuevo
        self.juego[servidor_id] = nuevo
        return cambio

    def en_liga(self, servidor_id) -> bool:
        return self.preferencias.get(servidor_id, True)

    def guardar_en_liga(self, servidor_id, en_liga, ahora) -> None:
        self.preferencias[servidor_id] = en_liga

    def membresia(self, semana, servidor_id) -> FilaLiga | None:
        return self.liga.get((semana, servidor_id))

    def membresia_anterior(self, servidor_id, antes_de) -> FilaLiga | None:
        previas = [f for (s, sid), f in self.liga.items() if sid == servidor_id and s < antes_de]
        return max(previas, key=lambda f: f.semana, default=None)

    def guardar_resultado(self, semana, servidor_id, resultado, posicion) -> None:
        f = self.liga[(semana, servidor_id)]
        self.liga[(semana, servidor_id)] = replace(f, resultado=resultado, posicion_final=posicion)

    def grupo_con_lugar(self, semana, division) -> int:
        conteo: dict[int, int] = {}
        for (s, _), f in self.liga.items():
            if s == semana and f.division == division:
                conteo[f.grupo] = conteo.get(f.grupo, 0) + 1
        for g in sorted(conteo):
            if conteo[g] < TAMANO_GRUPO:
                return g
        return max(conteo, default=-1) + 1

    def unirse(self, semana, servidor_id, division, grupo, ahora) -> None:
        self.liga.setdefault((semana, servidor_id), FilaLiga(semana, division, grupo))

    def miembros(self, semana, division, grupo) -> list[Miembro]:
        return [
            Miembro(sid, self.alias.get(sid, "Servidor"))
            for (s, sid), f in self.liga.items()
            if s == semana and f.division == division and f.grupo == grupo and self.preferencias.get(sid, True)
        ]

    def sinteticos(self) -> list[Sintetico]:
        return list(self.lista_sinteticos)

    def encuestas(self, servidor_ids):
        from app.gamificacion.encuesta import RespuestaEncuesta

        ids = set(servidor_ids)
        salida: dict = {}
        for s, *resto, creado in self.respuestas_encuesta:
            if s in ids:
                salida.setdefault(s, []).append(RespuestaEncuesta(creado, *resto))
        return salida

    def guardar_encuesta(self, servidor_id, preparado, valorado, satisfecho, omitida, ahora) -> None:
        self.respuestas_encuesta.append((servidor_id, preparado, valorado, satisfecho, omitida, ahora))

    def confirmar(self) -> None:
        self.confirmaciones += 1


@dataclass
class Contexto:
    perfil: Any = field(default_factory=lambda: USUARIO)
    ahora: datetime = AHORA


@pytest.fixture
def repo() -> RepoGamificacionFalso:
    return RepoGamificacionFalso()


@pytest.fixture
def ctx() -> Contexto:
    return Contexto()


@pytest.fixture
def cliente(repo, ctx):
    app.dependency_overrides[usuario_actual] = lambda: ctx.perfil
    app.dependency_overrides[repositorio_gamificacion] = lambda: repo
    app.dependency_overrides[ahora_utc] = lambda: ctx.ahora
    yield TestClient(app)
    app.dependency_overrides.clear()


def jugo(repo: RepoGamificacionFalso, perfil, cuando: datetime, juego="que_le_falto", momento="calentamiento") -> None:
    datos = {"juego": juego, "momento": momento, "aciertos": 2, "total": 3, "habilidades": ["empatia"]}
    repo.registrar_evento(perfil.id, "juego_completado", datos, cuando)


def sinteticos(n: int) -> list[Sintetico]:
    return [Sintetico(f"5e000000-0000-4000-8000-{i:012d}", f"Ejemplo {i}") for i in range(n)]


# GET /v1/gamificacion ----------------------------------------------------------------------------------------


def test_estado_vacio_de_quien_no_ha_practicado(cliente):
    estado = ok(cliente.get("/v1/gamificacion"), "gamificacion_estado")
    assert (estado["xp_total"], estado["racha"]["dias"], estado["nivel"]["numero"]) == (0, 0, 1)
    assert estado["meta_diaria"] == {
        "momentos": [{"momento": m, "hecho": False} for m in ("calentamiento", "reto", "bonus")],
        "hechos": 0, "total": 3, "cumplida": False,
    }
    assert estado["liga"] == {"participa": True, "division": "bronce", "posicion": 1, "jugadores": 1}


def test_estado_con_la_sesion_de_hoy_y_racha(cliente, repo):
    jugo(repo, USUARIO, AHORA - timedelta(days=1))
    for i, momento in enumerate(("calentamiento", "reto", "bonus")):
        jugo(repo, USUARIO, AHORA + timedelta(minutes=i), momento=momento)
    repo.registrar_evento(USUARIO.id, "respuesta_pregunta", {"correcta": True, "habilidad_id": "empatia"}, AHORA)
    repo.registrar_evento(USUARIO.id, "fichas_confianza", {"fichas": 6}, AHORA)
    repo.casos.append((SERVIDOR_USUARIO, AHORA - timedelta(days=2)))
    estado = ok(cliente.get("/v1/gamificacion"), "gamificacion_estado")
    # Caso de anteayer 10 · ayer 10 + 5 (racha de 2) · hoy 10 + 10 (racha de 3) + 10 + 20 (bonus) + 5 · fichas 6.
    assert estado["xp_total"] == 10 + 15 + 20 + 10 + 20 + 5 + 6
    assert estado["xp_semana"] == estado["xp_total"] - 6  # las fichas no cuentan en la liga
    assert estado["xp_hoy"] == 20 + 10 + 20 + 5
    assert estado["racha"] == {"dias": 3, "practico_hoy": True, "record": 3}
    assert estado["meta_diaria"]["cumplida"] is True and estado["meta_diaria"]["hechos"] == 3
    assert estado["nivel"]["numero"] == 2
    # Queda la copia en `juego` para GET /v1/juego y GET /v1/yo.
    assert repo.juego[SERVIDOR_USUARIO] == (3, date(2026, 12, 12), estado["xp_total"], estado["xp_semana"])


def test_solo_rol_usuario(cliente, ctx):
    ctx.perfil = ADMIN
    for metodo, ruta, cuerpo in (("GET", "/v1/gamificacion", None), ("GET", "/v1/liga", None),
                                 ("PATCH", "/v1/liga/preferencia", {"en_liga": False}),
                                 ("POST", "/v1/pausa", {"segundos": 60})):
        error(cliente.request(metodo, ruta, json=cuerpo), 403, "SIN_PERMISO")


def test_sin_token_401():
    app.dependency_overrides.clear()
    error(TestClient(app).get("/v1/gamificacion"), 401, "NO_AUTENTICADO")


def test_quien_no_tiene_servidor_ve_todo_en_cero(cliente, ctx):
    ctx.perfil = SIN_SERVIDOR
    estado = ok(cliente.get("/v1/gamificacion"), "gamificacion_estado")
    assert estado["xp_total"] == 0 and estado["liga"]["participa"] is False


# GET /v1/liga -------------------------------------------------------------------------------------------------


def test_liga_llena_el_grupo_con_jugadores_de_ejemplo_marcados(cliente, repo):
    repo.lista_sinteticos = sinteticos(200)
    jugo(repo, USUARIO, AHORA)
    liga = ok(cliente.get("/v1/liga"), "liga_semanal")
    assert liga["semana"] == "2026-12-07" and liga["cierra"] == "2026-12-14T05:00:00Z"
    assert (liga["participa"], liga["division"], liga["grupo"]) == (True, "bronce", 0)
    assert len(liga["jugadores"]) == TAMANO_GRUPO and liga["hay_sinteticos"] is True
    yo = [j for j in liga["jugadores"] if j["soy_yo"]]
    assert len(yo) == 1 and yo[0]["alias"] == "Laura" and yo[0]["sintetico"] is False and yo[0]["xp_semana"] == 10
    assert sum(j["sintetico"] for j in liga["jugadores"]) == TAMANO_GRUPO - 1
    assert [j["posicion"] for j in liga["jugadores"]] == list(range(1, TAMANO_GRUPO + 1))
    xps = [j["xp_semana"] for j in liga["jugadores"]]
    assert xps == sorted(xps, reverse=True)
    assert liga["cupos"] == {"suben": 5, "bajan": 0}  # en bronce nadie baja
    assert repo.confirmaciones == 1


def test_dos_colegas_quedan_en_el_mismo_grupo(cliente, repo, ctx):
    ok(cliente.get("/v1/liga"), "liga_semanal")
    ctx.perfil = OTRO
    liga = ok(cliente.get("/v1/liga"), "liga_semanal")
    assert {j["alias"] for j in liga["jugadores"]} == {"Laura", "Pedro"}
    assert liga["hay_sinteticos"] is False  # sin jugadores sintéticos, el grupo es de personas reales


def test_al_cambiar_de_semana_se_guarda_el_resultado_y_sube(cliente, repo, ctx):
    repo.lista_sinteticos = sinteticos(200)
    for d in range(5):  # practica toda la semana: queda de primera en su grupo de bronce
        for i, momento in enumerate(("calentamiento", "reto", "bonus")):
            jugo(repo, USUARIO, datetime(2026, 12, 7 + d, 14, i, tzinfo=UTC), momento=momento)
    ctx.ahora = datetime(2026, 12, 8, 14, tzinfo=UTC)
    ok(cliente.get("/v1/liga"), "liga_semanal")
    ctx.ahora = datetime(2026, 12, 15, 14, tzinfo=UTC)  # martes de la semana siguiente
    liga = ok(cliente.get("/v1/liga"), "liga_semanal")
    assert liga["semana"] == "2026-12-14" and liga["division"] == "plata"
    assert liga["anterior"]["resultado"] == "sube" and liga["anterior"]["division"] == "bronce"
    assert liga["anterior"]["posicion"] <= 5
    assert repo.liga[(LUNES, SERVIDOR_USUARIO)].resultado == "sube"


def test_quien_no_practica_en_plata_baja(cliente, repo, ctx):
    repo.lista_sinteticos = sinteticos(200)
    repo.liga[(LUNES, SERVIDOR_USUARIO)] = FilaLiga(LUNES, "plata", 0)
    ctx.ahora = datetime(2026, 12, 15, 14, tzinfo=UTC)
    liga = ok(cliente.get("/v1/liga"), "liga_semanal")
    assert liga["anterior"]["resultado"] == "baja" and liga["division"] == "bronce"


# D23 ------------------------------------------------------------------------------------------------------------


def test_quien_no_quiere_aparecer_sale_de_la_liga_y_los_demas_no_lo_ven(cliente, repo, ctx):
    ok(cliente.get("/v1/liga"), "liga_semanal")
    respuesta = ok(cliente.patch("/v1/liga/preferencia", json={"en_liga": False}), "liga_preferencia")
    assert respuesta == {"en_liga": False}
    liga = ok(cliente.get("/v1/liga"), "liga_semanal")
    assert liga["participa"] is False and liga["jugadores"] == [] and liga["division"] is None
    ctx.perfil = OTRO
    assert {j["alias"] for j in ok(cliente.get("/v1/liga"), "liga_semanal")["jugadores"]} == {"Pedro"}
    ctx.perfil = USUARIO
    ok(cliente.patch("/v1/liga/preferencia", json={"en_liga": True}), "liga_preferencia")
    assert {j["alias"] for j in ok(cliente.get("/v1/liga"), "liga_semanal")["jugadores"]} == {"Laura", "Pedro"}


@pytest.mark.parametrize("cuerpo", [{}, {"en_liga": "no"}, {"en_liga": 0}, {"en_liga": True, "otro": 1}])
def test_preferencia_invalida(cliente, cuerpo):
    error(cliente.patch("/v1/liga/preferencia", json=cuerpo), 422, "VALIDACION")


# POST /v1/pausa -------------------------------------------------------------------------------------------------


def test_pausa_deja_juego_completado_sin_aciertos_y_suma_una_vez_al_dia(cliente, repo):
    primera = ok(cliente.post("/v1/pausa", json={"segundos": 75, "momento": "bonus"}), "gamificacion_estado")
    assert repo.eventos[-1].tipo == "juego_completado"
    assert repo.eventos[-1].datos == {"juego": "pausa_activa", "momento": "bonus", "aciertos": 0, "total": 0,
                                      "habilidades": ["autocuidado"], "segundos": 75}
    assert primera["xp_total"] == 5 and primera["racha"]["dias"] == 0  # la pausa no es un reto
    assert primera["meta_diaria"]["momentos"][2] == {"momento": "bonus", "hecho": True}
    segunda = ok(cliente.post("/v1/pausa", json={"segundos": 60}), "gamificacion_estado")
    assert segunda["xp_total"] == 5


def test_pausa_de_quien_no_tiene_servidor_se_lo_crea(cliente, repo, ctx):
    ctx.perfil = SIN_SERVIDOR
    ok(cliente.post("/v1/pausa", json={"segundos": 60}), "gamificacion_estado")
    assert repo.servidores[SIN_SERVIDOR.id] is not None and repo.alias[repo.servidores[SIN_SERVIDOR.id]] == "Ana"


@pytest.mark.parametrize("cuerpo", [{}, {"segundos": 5}, {"segundos": 60, "momento": "otro"}, {"segundos": 60, "x": 1}])
def test_pausa_invalida(cliente, cuerpo):
    error(cliente.post("/v1/pausa", json=cuerpo), 422, "VALIDACION")


# Las consultas compilan para Postgres --------------------------------------------------------------------------


def test_las_consultas_compilan(monkeypatch):
    ejecutadas = []

    class Sesion:
        def execute(self, consulta):
            ejecutadas.append(str(consulta.compile(dialect=postgresql.dialect())))

            class R:
                def all(self):
                    return []

                def first(self):
                    return None

                def scalar_one_or_none(self):
                    return None

            return R()

    r = RepositorioGamificacion(Sesion())  # type: ignore[arg-type]
    s = uuid.uuid4()
    r.actividades([s], AHORA - timedelta(days=7), AHORA)
    r.en_liga(s)
    r.membresia(LUNES, s)
    r.membresia_anterior(s, LUNES)
    r.grupo_con_lugar(LUNES, "bronce")
    r.miembros(LUNES, "bronce", 0)
    r.sinteticos()
    r.sincronizar_juego(s, 1, date(2026, 12, 12), 10, 10)
    r.unirse(LUNES, s, "bronce", 0, AHORA)
    r.guardar_en_liga(s, False, AHORA)
    r.guardar_resultado(LUNES, s, "sube", 1)
    texto = "\n".join(ejecutadas)
    assert "coalesce(preferencias_juego.en_liga" in texto
    assert "ON CONFLICT" in texto and "respuestas.autoevaluacion IS NOT NULL" in texto


# Encuesta de satisfacción laboral ---------------------------------------------------------------------------------


def test_encuesta_tras_la_primera_sesion_y_cada_4_semanas(cliente, repo, ctx):
    antes = ok(cliente.get("/v1/gamificacion/encuesta"), "gamificacion_encuesta")
    assert antes["pendiente"] is False and [i["id"] for i in antes["items"]] == ["preparado", "valorado", "satisfecho"]
    jugo(repo, USUARIO, AHORA - timedelta(hours=1))
    assert ok(cliente.get("/v1/gamificacion/encuesta"), "gamificacion_encuesta")["motivo"] == "primera"
    hecha = ok(cliente.post("/v1/gamificacion/encuesta", json={"preparado": 4, "satisfecho": 5}), "gamificacion_encuesta")
    assert hecha["pendiente"] is False and hecha["proxima"] == "2027-01-09"
    assert repo.respuestas_encuesta[-1][:5] == (SERVIDOR_USUARIO, 4, None, 5, False)
    ctx.ahora = AHORA + timedelta(days=28)
    assert ok(cliente.get("/v1/gamificacion/encuesta"), "gamificacion_encuesta")["motivo"] == "seguimiento"
    ok(cliente.post("/v1/gamificacion/encuesta", json={"omitida": True}), "gamificacion_encuesta")
    assert repo.respuestas_encuesta[-1][1:5] == (None, None, None, True)


@pytest.mark.parametrize("cuerpo", [{}, {"preparado": 6}, {"preparado": 0}, {"omitida": True, "valorado": 3},
                                    {"valorado": "4"}, {"satisfecho": 3, "otro": 1}, {"omitida": False}])
def test_encuesta_invalida(cliente, cuerpo):
    error(cliente.post("/v1/gamificacion/encuesta", json=cuerpo), 422, "VALIDACION")


def test_sembrar_satisfaccion_solo_toca_sinteticos():
    import importlib.util
    import pathlib

    ruta = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "sembrar_satisfaccion.py"
    spec = importlib.util.spec_from_file_location("sembrar_satisfaccion", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    consulta = str(modulo.CONSULTA_SINTETICOS.compile(dialect=postgresql.dialect()))
    assert "servidores.sintetico IS true" in consulta
    ids = [uuid.UUID(int=7), uuid.UUID(int=8)]
    filas = modulo.filas(ids, AHORA)
    assert filas and {f["servidor_id"] for f in filas} <= set(ids)
    assert filas == modulo.filas(ids, AHORA)  # mismos ids: idempotente
    assert all(f["omitida"] or any(f[k] for k in ("preparado", "valorado", "satisfecho")) for f in filas)
    assert "ON CONFLICT (id) DO NOTHING" in str(modulo.sentencia(filas[:1]).compile(dialect=postgresql.dialect()))

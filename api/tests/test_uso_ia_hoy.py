"""Medidor de uso de la IA (`GET /v1/admin/uso-ia/hoy`): gasto de hoy en Bogotá frente al tope, por tarea.
La ruta se prueba con un repositorio en memoria; la consulta, con SQLite en memoria."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, insert
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from test_practica import ADMIN, ADMIN_DEMO, USUARIO, cumple, error

from app.agentes.costo import ConfigJuegosIA, config_juegos_ia, inicio_del_dia
from app.auth import usuario_actual
from app.db.modelos import UsoIa
from app.main import app
from app.motor.servicio import ahora_utc
from app.uso_ia.repositorio import RepositorioUsoIA, UsoPorTarea, repositorio_uso_ia

# 13 de diciembre, 9:30 a. m. en Bogotá (14:30 UTC).
AHORA = datetime(2026, 12, 13, 14, 30, tzinfo=timezone.utc)
CFG = ConfigJuegosIA(_env_file=None, ia_limite_diario_usd=5.0)


@dataclass
class RepositorioFalso:
    filas: list[dict] = field(default_factory=list)
    desde: datetime | None = None

    def por_tarea_desde(self, desde: datetime) -> list[UsoPorTarea]:
        self.desde = desde
        tareas: dict[str, list[float]] = {}
        for f in self.filas:
            if f["creado"] >= desde:
                tareas.setdefault(f["juego"], []).append(f["costo_usd"])
        return [UsoPorTarea(t, len(c), sum(c)) for t, c in tareas.items()]


@pytest.fixture
def repo() -> RepositorioFalso:
    return RepositorioFalso()


@pytest.fixture
def http(repo):
    app.dependency_overrides[repositorio_uso_ia] = lambda: repo
    app.dependency_overrides[config_juegos_ia] = lambda: CFG
    app.dependency_overrides[ahora_utc] = lambda: AHORA
    yield TestClient(app)
    app.dependency_overrides.clear()


def como(perfil) -> None:
    app.dependency_overrides[usuario_actual] = lambda: perfil


def fila(juego: str, costo: float, creado: datetime = AHORA) -> dict:
    return {"juego": juego, "costo_usd": costo, "creado": creado}


def test_suma_lo_de_hoy_por_tarea_de_mayor_a_menor_gasto(http, repo):
    como(ADMIN)
    medianoche = inicio_del_dia(AHORA)
    repo.filas = [
        fila("chat", 0.01), fila("chat", 0.02), fila("conversacion", 0.5),
        fila("traducelo_claro", 0.004, medianoche),  # la medianoche de Bogotá ya es hoy
        fila("conversacion", 3.0, medianoche - timedelta(seconds=1)),  # ayer: no cuenta
    ]
    r = http.get("/v1/admin/uso-ia/hoy")
    assert r.status_code == 200, r.text
    cuerpo = cumple("uso_ia_hoy", r.json())
    assert repo.desde == datetime(2026, 12, 13, 5, 0, tzinfo=timezone.utc)
    assert cuerpo["fecha"] == "2026-12-13"
    assert cuerpo["tope_usd"] == 5.0
    assert cuerpo["llamadas"] == 4
    assert cuerpo["gasto_usd"] == pytest.approx(0.534)
    assert [t["tarea"] for t in cuerpo["por_tarea"]] == ["conversacion", "chat", "traducelo_claro"]
    assert cuerpo["por_tarea"][1] == {"tarea": "chat", "llamadas": 2, "gasto_usd": pytest.approx(0.03)}


def test_sin_uso_hoy_devuelve_ceros(http):
    como(ADMIN)
    cuerpo = cumple("uso_ia_hoy", http.get("/v1/admin/uso-ia/hoy").json())
    assert cuerpo == {"fecha": "2026-12-13", "gasto_usd": 0, "tope_usd": 5.0, "llamadas": 0, "por_tarea": []}


def test_solo_agregados_sin_datos_personales(http, repo):
    como(ADMIN)
    repo.filas = [fila("chat", 0.01)]
    texto = http.get("/v1/admin/uso-ia/hoy").text
    assert "perfil" not in texto and "@" not in texto


def test_el_admin_demo_tambien_lo_ve(http):
    como(ADMIN_DEMO)
    assert http.get("/v1/admin/uso-ia/hoy").status_code == 200


def test_un_usuario_no_lo_ve_403(http):
    como(USUARIO)
    error(http.get("/v1/admin/uso-ia/hoy"), 403, "SIN_PERMISO")


def test_sin_sesion_401(http):
    error(http.get("/v1/admin/uso-ia/hoy"), 401, "NO_AUTENTICADO")


def test_la_consulta_agrupa_por_tarea_desde_la_medianoche():
    motor = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    UsoIa.__table__.create(motor)
    medianoche = inicio_del_dia(AHORA)
    filas = [("chat", 0.01, AHORA), ("chat", 0.02, AHORA), ("conversacion", 0.5, AHORA),
             ("conversacion", 3.0, medianoche - timedelta(hours=1))]
    with Session(motor) as sesion:
        sesion.execute(insert(UsoIa.__table__), [
            {"id": i, "perfil_id": None if i % 2 else uuid4(), "juego": j, "agente": "evaluador",
             "modelo": "claude-haiku-5-5", "tokens_entrada": 10, "tokens_salida": 5, "costo_usd": c, "creado": t}
            for i, (j, c, t) in enumerate(filas, start=1)
        ])
        sesion.commit()
        resultado = {f.tarea: f for f in RepositorioUsoIA(sesion).por_tarea_desde(medianoche)}
    assert set(resultado) == {"chat", "conversacion"}
    assert resultado["chat"].llamadas == 2 and resultado["chat"].gasto_usd == pytest.approx(0.03)
    assert resultado["conversacion"].llamadas == 1 and resultado["conversacion"].gasto_usd == pytest.approx(0.5)

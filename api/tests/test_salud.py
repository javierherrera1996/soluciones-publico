from fastapi.testclient import TestClient

from app.config import Config
from app.main import app
from app.routers import salud

cliente = TestClient(app)


def test_salud_sin_base(monkeypatch):
    monkeypatch.setattr(salud, "base_disponible", lambda url: False)
    r = cliente.get("/salud")
    assert r.status_code == 200
    assert r.json() == {"estado": "ok", "db": False}


def test_salud_con_base(monkeypatch):
    monkeypatch.setattr(salud, "base_disponible", lambda url: True)
    assert cliente.get("/salud").json() == {"estado": "ok", "db": True}


def test_salud_sin_url_no_intenta_conectar():
    assert salud.base_disponible("") is False


def test_url_de_supabase_usa_psycopg():
    cfg = Config(database_url="postgresql://u:p@host:5432/postgres")
    assert cfg.url_base == "postgresql+psycopg://u:p@host:5432/postgres"
    assert Config(database_url="postgres://u:p@h/db").url_base == "postgresql+psycopg://u:p@h/db"


def test_cors_permite_el_front_local():
    r = cliente.options(
        "/salud",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"

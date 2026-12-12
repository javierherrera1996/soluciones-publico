"""Variables del sprint 3 (SPEC §3): existen, vacías por defecto, y se leen del entorno."""

import pytest

from app.config import Config

NUEVAS = ("ANTHROPIC_API_KEY", "VAPID_CLAVE_PUBLICA", "VAPID_CLAVE_PRIVADA", "VAPID_CORREO", "CRON_SECRETO")


def test_vacias_por_defecto(monkeypatch):
    for variable in NUEVAS:
        monkeypatch.delenv(variable, raising=False)
    cfg = Config(_env_file=None)
    assert all(getattr(cfg, v.lower()) == "" for v in NUEVAS)


@pytest.mark.parametrize("variable", NUEVAS)
def test_se_leen_del_entorno(monkeypatch, variable):
    monkeypatch.setenv(variable, "valor-de-prueba")
    assert getattr(Config(_env_file=None), variable.lower()) == "valor-de-prueba"


def test_estan_en_env_example():
    from pathlib import Path

    ejemplo = (Path(__file__).resolve().parents[1] / ".env.example").read_text(encoding="utf-8")
    for variable in NUEVAS:
        assert f"\n{variable}=\n" in ejemplo, variable

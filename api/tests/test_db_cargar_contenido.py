"""Cargador de contenido/casos/: validación sin base y forma del upsert."""

import json
import shutil
from contextlib import contextmanager
from pathlib import Path

import pytest
from sqlalchemy.dialects import postgresql

from scripts import cargar_contenido

EJEMPLO = Path(__file__).resolve().parents[2] / "contratos" / "ejemplos" / "caso_contenido.json"


@pytest.fixture
def carpeta(tmp_path: Path) -> Path:
    shutil.copy(EJEMPLO, tmp_path / "caso-ventanilla-prisa.json")
    return tmp_path


def _escribir(carpeta: Path, nombre: str, **cambios) -> None:
    caso = json.loads(EJEMPLO.read_text(encoding="utf-8")) | cambios
    (carpeta / nombre).write_text(json.dumps(caso, ensure_ascii=False), encoding="utf-8")


def test_caso_valido(carpeta, monkeypatch, capsys):
    monkeypatch.setattr(cargar_contenido, "cargar", lambda casos: pytest.fail("--validar no debe conectarse"))
    casos, errores = cargar_contenido.validar(carpeta)
    assert errores == []
    assert [c["id"] for _, c in casos] == ["caso-ventanilla-prisa"]
    assert cargar_contenido.main(["--validar", "--dir", str(carpeta)]) == 0
    assert "Casos válidos: 1." in capsys.readouterr().out


def test_caso_invalido(carpeta, capsys):
    caso = json.loads(EJEMPLO.read_text(encoding="utf-8"))
    del caso["canal"]
    caso["habilidades"] = ["paciencia"]
    (carpeta / "caso-malo.json").write_text(json.dumps(caso), encoding="utf-8")
    _, errores = cargar_contenido.validar(carpeta)
    assert len(errores) == 2
    assert all(e.startswith("caso-malo.json:") for e in errores)
    assert any("'canal' is a required property" in e for e in errores)
    assert any("habilidades/0" in e for e in errores)
    assert cargar_contenido.main(["--validar", "--dir", str(carpeta)]) == 1
    assert "No se cargó ningún caso." in capsys.readouterr().out


def test_id_u_orden_repetido(carpeta):
    _escribir(carpeta, "otro.json", orden=2)  # mismo id que el ejemplo
    _escribir(carpeta, "tercero.json", id="caso-tercero")  # mismo orden que el ejemplo
    _, errores = cargar_contenido.validar(carpeta)
    assert any("otro.json: el id caso-ventanilla-prisa ya está" in e for e in errores)
    assert any("tercero.json: el orden 1 ya está" in e for e in errores)


def test_json_roto_y_carpeta_vacia(tmp_path):
    assert cargar_contenido.validar(tmp_path)[1] == [f"no hay casos (*.json) en {tmp_path}"]
    (tmp_path / "roto.json").write_text("{", encoding="utf-8")
    assert cargar_contenido.validar(tmp_path)[1][0].startswith("roto.json: no es un JSON válido")


def test_carga_hace_upsert_por_id(carpeta, monkeypatch):
    ejecutado = {}

    class Conexion:
        def execute(self, sentencia, filas):
            ejecutado["sql"] = str(sentencia.compile(dialect=postgresql.dialect()))
            ejecutado["filas"] = filas

    class Motor:
        @contextmanager
        def begin(self):
            yield Conexion()

    monkeypatch.setattr("app.db.sesion.motor", lambda: Motor())
    assert cargar_contenido.main(["--dir", str(carpeta)]) == 0
    assert "INSERT INTO casos" in ejecutado["sql"]
    assert "ON CONFLICT (id) DO UPDATE SET titulo = excluded.titulo" in ejecutado["sql"]
    assert "canal = excluded.canal" in ejecutado["sql"]
    [fila] = ejecutado["filas"]
    assert fila["id"] == "caso-ventanilla-prisa" and fila["canal"] == "ventanilla" and fila["orden"] == 1
    assert "respuesta_modelo" in fila and fila["perfil"]["animo"] == "molesto"

"""Cargador de contenido (HAC-8): la rúbrica se valida contra `rubrica` y se guarda con id 'principal'."""

import json
import shutil
from contextlib import contextmanager
from pathlib import Path

import pytest
from sqlalchemy.dialects import postgresql

from scripts import cargar_contenido

RAIZ = Path(__file__).resolve().parents[2]
RUBRICA = RAIZ / "contenido" / "rubrica.json"
EJEMPLO_CASO = RAIZ / "contratos" / "ejemplos" / "caso_contenido.json"


@pytest.fixture
def casos(tmp_path: Path) -> Path:
    carpeta = tmp_path / "casos"
    carpeta.mkdir()
    shutil.copy(EJEMPLO_CASO, carpeta / "caso-ventanilla-prisa.json")
    return carpeta


def _rubrica(tmp_path: Path, cambiar=None) -> Path:
    datos = json.loads(RUBRICA.read_text(encoding="utf-8"))
    if cambiar:
        cambiar(datos)
    ruta = tmp_path / "rubrica.json"
    ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    return ruta


def test_la_rubrica_del_repositorio_es_valida():
    rubrica, errores = cargar_contenido.validar_rubrica(RUBRICA)
    assert errores == []
    assert [c["id"] for c in rubrica["criterios"]] == ["empatia", "claridad", "solucion", "plazo"]


def test_rubrica_sin_ancla(tmp_path):
    ruta = _rubrica(tmp_path, lambda d: d["criterios"][3]["anclas"].pop("0.5"))
    rubrica, errores = cargar_contenido.validar_rubrica(ruta)
    assert rubrica is None
    assert errores == ["rubrica.json: criterios/3/anclas: '0.5' is a required property"]


def test_rubrica_con_criterio_repetido(tmp_path):
    def repetir(d):
        d["criterios"][3]["id"] = "empatia"

    rubrica, errores = cargar_contenido.validar_rubrica(_rubrica(tmp_path, repetir))
    assert rubrica is None and errores == ["rubrica.json: criterios repetidos: empatia"]


def test_rubrica_rota_o_ausente(tmp_path):
    rota = tmp_path / "rota.json"
    rota.write_text("{", encoding="utf-8")
    assert cargar_contenido.validar_rubrica(rota)[1][0].startswith("rota.json: no es un JSON válido")
    falta = tmp_path / "no-esta.json"
    assert cargar_contenido.validar_rubrica(falta) == (None, [f"no-esta.json: no existe ({falta})"])


def test_validar_incluye_la_rubrica(casos, monkeypatch, capsys):
    monkeypatch.setattr(cargar_contenido, "cargar", lambda *a: pytest.fail("--validar no debe conectarse"))
    assert cargar_contenido.main(["--validar", "--dir", str(casos)]) == 0
    salida = capsys.readouterr().out
    assert "✓ rubrica.json (rúbrica, 4 criterios)" in salida
    assert "Casos válidos: 1. Rúbrica válida." in salida


def test_rubrica_invalida_no_carga_nada(casos, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cargar_contenido, "cargar", lambda *a: pytest.fail("no debe cargar nada"))
    ruta = _rubrica(tmp_path, lambda d: d["criterios"].pop())
    assert cargar_contenido.main(["--dir", str(casos), "--rubrica", str(ruta)]) == 1
    salida = capsys.readouterr().out
    assert "✗ rubrica.json: criterios: " in salida
    assert "No se cargó ningún caso. Tampoco la rúbrica." in salida


class MotorQueAnota:
    def __init__(self):
        self.transacciones: list[list[tuple[str, object]]] = []

    @contextmanager
    def begin(self):
        ejecutadas: list[tuple[str, object]] = []
        motor = self

        class Conexion:
            def execute(self, sentencia, parametros):
                # Como al ejecutar: con un solo diccionario, solo se insertan sus columnas.
                columnas = list(parametros) if isinstance(parametros, dict) else None
                sql = sentencia.compile(dialect=postgresql.dialect(), column_keys=columnas)
                ejecutadas.append((str(sql), parametros))

        yield Conexion()
        motor.transacciones.append(ejecutadas)


def test_carga_rubrica_y_casos_en_una_transaccion(casos, monkeypatch, capsys):
    motor = MotorQueAnota()
    monkeypatch.setattr("app.db.sesion.motor", lambda: motor)
    assert cargar_contenido.main(["--dir", str(casos)]) == 0
    assert "Rúbrica guardada en la tabla rubricas con id 'principal'." in capsys.readouterr().out
    [transaccion] = motor.transacciones
    (sql_rubrica, fila_rubrica), (sql_casos, _) = transaccion
    assert "INSERT INTO rubricas (id, criterios) VALUES" in sql_rubrica  # `actualizado` lo pone la base
    assert "ON CONFLICT (id) DO UPDATE SET criterios = excluded.criterios, actualizado = now()" in sql_rubrica
    criterios = json.loads(RUBRICA.read_text(encoding="utf-8"))["criterios"]
    assert fila_rubrica == {"id": "principal", "criterios": criterios}
    assert "INSERT INTO casos" in sql_casos


def test_cargar_sin_rubrica_solo_casos(monkeypatch):
    motor = MotorQueAnota()
    monkeypatch.setattr("app.db.sesion.motor", lambda: motor)
    caso = json.loads(EJEMPLO_CASO.read_text(encoding="utf-8"))
    assert cargar_contenido.cargar([caso]) == 1
    [[(sql, _)]] = motor.transacciones
    assert "INSERT INTO casos" in sql

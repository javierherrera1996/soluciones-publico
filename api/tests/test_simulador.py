"""Simulador de aprendices (HAC-43): motor adaptativo contra orden fijo, con las funciones de app/motor/."""

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from app.gamificacion import simulador
from app.gamificacion.simulador import ConfigSimulacion, crear_aprendices, crear_banco, orden_fijo, simular
from scripts import simular_aprendices

RAIZ = Path(__file__).resolve().parents[2]
SCHEMA = json.loads((RAIZ / "contratos" / "schemas" / "aprendizaje_simulacion.schema.json").read_text())
CFG = ConfigSimulacion(aprendices=24, sesiones=30)


def cumple(datos) -> None:
    v = Draft202012Validator(SCHEMA, format_checker=Draft202012Validator.FORMAT_CHECKER)
    fallas = [f"{'/'.join(map(str, e.path))}: {e.message}" for e in v.iter_errors(datos)]
    assert not fallas, fallas


@pytest.fixture(scope="module")
def resultado():
    return simular(CFG)


def test_el_motor_adaptativo_domina_en_menos_sesiones_que_el_orden_fijo(resultado):
    a = resultado["estrategias"]["adaptativo"]["sesiones_hasta_dominar"]
    f = resultado["estrategias"]["orden_fijo"]["sesiones_hasta_dominar"]
    assert a["mediana"] is not None
    assert f["mediana"] is None or a["mediana"] < f["mediana"]
    assert a["dominaron_pct"] >= f["dominaron_pct"]
    assert "motor adaptativo" in resultado["conclusion"]


def test_curvas_desde_la_sesion_0_y_el_error_del_bkt_baja(resultado):
    for e in resultado["estrategias"].values():
        curva = e["curva"]
        assert [p["sesion"] for p in curva] == list(range(CFG.sesiones + 1))
        assert curva[0]["dominio_estimado"] == 0.3  # P(L0) del motor
        assert curva[-1]["dominio_real"] > curva[0]["dominio_real"]
        assert curva[-1]["error_bkt"] < curva[0]["error_bkt"]
        assert e["error_bkt_final"] == curva[-1]["error_bkt"]


def test_las_dos_estrategias_empiezan_con_los_mismos_aprendices(resultado):
    a, f = (resultado["estrategias"][e]["curva"][0] for e in ("adaptativo", "orden_fijo"))
    assert a["dominio_real"] == f["dominio_real"]


def test_es_determinista():
    cfg = ConfigSimulacion(aprendices=4, sesiones=6)
    assert simular(cfg) == simular(cfg)
    assert simular(ConfigSimulacion(aprendices=4, sesiones=6, semilla=1)) != simular(cfg)


def test_banco_y_orden_fijo():
    banco = crear_banco(CFG)
    assert len(banco) == len(CFG.habilidades) * CFG.retos_por_habilidad
    fijo = orden_fijo(banco, CFG.habilidades)
    assert sorted(c.id for c in fijo) == sorted(c.id for c in banco)
    assert [c.habilidad_id for c in fijo[: len(CFG.habilidades)]] == list(CFG.habilidades)  # alterna habilidades
    aprendices = crear_aprendices(CFG)
    assert len({a.clave for a in aprendices}) == CFG.aprendices
    assert all(0.08 <= a.aprende <= 0.25 for a in aprendices)


def test_usa_el_selector_del_motor_sin_copiarlo():
    from app.motor import selector, servicio

    assert simulador.elegir is selector.elegir
    assert simulador.tras_observar is servicio.tras_observar


def test_el_script_escribe_un_resultado_valido(tmp_path, capsys):
    salida = tmp_path / "resultado.json"
    assert simular_aprendices.main(["--aprendices", "3", "--sesiones", "4", "--salida", str(salida)]) == 0
    datos = json.loads(salida.read_text(encoding="utf-8"))
    cumple(datos)
    assert datos["parametros"]["aprendices"] == 3
    assert "Guardado en" in capsys.readouterr().out


def test_el_resultado_del_repositorio_cumple_su_schema():
    datos = json.loads((RAIZ / "contenido" / "simulacion" / "resultado.json").read_text(encoding="utf-8"))
    cumple(datos)
    assert datos["parametros"]["aprendices"] >= 100 and datos["sintetico"] is True


def test_el_panel_del_front_usa_el_mismo_resultado():
    contenido = (RAIZ / "contenido" / "simulacion" / "resultado.json").read_text(encoding="utf-8")
    assert (RAIZ / "web" / "src" / "panel" / "simulacion.json").read_text(encoding="utf-8") == contenido

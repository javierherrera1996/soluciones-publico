"""Panel de confianza e impacto (HAC-33 a HAC-36): siembra de los 200 sintéticos, GET /v1/admin/impacto y el CSV.

Sin red ni Postgres: la base es SQLite en memoria con las tablas del SPEC §4 que se usan (las crea
`scripts/sembrar_sinteticos.preparar_sqlite`) y quien entra se reemplaza con dependency_overrides.
"""

import json
import pathlib
import uuid
from collections import Counter
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth import usuario_actual
from app.db import modelos as m
from app.db.sesion import obtener_sesion
from app.esquemas import Perfil
from app.impacto import datos
from app.impacto.gemelos import VARIABLES, Grupo, gemelos
from app.impacto.panel import construir_panel, dominio_en, practica_hasta
from app.main import app
from scripts import sembrar_sinteticos as sembrador

SCHEMAS = pathlib.Path(__file__).resolve().parents[2] / "contratos" / "schemas"
_TODOS = [json.loads(r.read_text(encoding="utf-8")) for r in SCHEMAS.glob("*.schema.json")]
_REGISTRO = Registry().with_resources((s["$id"], Resource.from_contents(s)) for s in _TODOS)
AHORA = datetime(2026, 12, 13, 8, 0, tzinfo=UTC)


def validar(nombre: str, datos_: dict) -> None:
    esquema = json.loads((SCHEMAS / f"{nombre}.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator(esquema, registry=_REGISTRO, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(datos_)


ADMIN = Perfil(
    id=uuid.UUID("6b8e2f4a-1c3d-4e5f-8a9b-0c1d2e3f4a5b"), correo="marta.ruiz@ejemplo.test", nombre="Marta Ruiz",
    rol="admin", proveedor="azure", es_demo=False, entidad=None,
)
ADMIN_DEMO = Perfil(
    id=uuid.UUID("0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d"), correo="admin.demo@ejemplo.test", nombre="Admin demo",
    rol="admin", proveedor="email", es_demo=True, entidad=None,
)
USUARIA = Perfil(
    id=uuid.UUID("1f0c6c1e-7a52-4c1b-9d8e-2b6a1d3c4e5f"), correo="laura.gomez@ejemplo.test", nombre="Laura Gómez",
    rol="usuario", proveedor="google", es_demo=False, entidad="Secretaría de Movilidad",
)


def base_nueva():
    motor = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    sembrador.preparar_sqlite(motor)
    return motor


def sembrar(motor, n: int = sembrador.N):
    with Session(motor) as sesion:
        jugadores = sembrador.sembrar(sesion, AHORA, n=n)
        sesion.commit()
    return jugadores


@pytest.fixture(scope="module")
def sembrada():
    motor = base_nueva()
    sembrar(motor)
    return motor


@pytest.fixture(scope="module")
def panel(sembrada) -> dict:
    with Session(sembrada) as sesion:
        return construir_panel(datos.cargar(sesion), "todos", AHORA)


def cliente_con(motor) -> TestClient:
    def sesion_prueba():
        with Session(motor) as sesion:
            yield sesion

    app.dependency_overrides[obtener_sesion] = sesion_prueba
    return TestClient(app)


@pytest.fixture
def cliente(sembrada):
    yield cliente_con(sembrada)
    app.dependency_overrides.clear()


def como(perfil: Perfil) -> None:
    app.dependency_overrides[usuario_actual] = lambda: perfil


def contar(motor, modelo, *condiciones) -> int:
    with Session(motor) as s:
        return s.scalar(select(func.count()).select_from(modelo).where(*condiciones))


def agregar_reales(motor, por_entidad: dict[str, int]) -> None:
    """Personas reales (sintetico = false) con las 3 rondas de los 4 juegos, para probar grupos pequeños."""
    with Session(motor) as s:
        entidades = dict(s.execute(select(m.Entidad.nombre, m.Entidad.id)).all())
        k = 0
        for entidad, cuantas in por_entidad.items():
            for _ in range(cuantas):
                k += 1
                servidor = m.Servidor(alias=f"Real {k}", entidad_id=entidades[entidad], canal="ventanilla",
                                      pop_up_asignado=k % 2 == 0)
                s.add(servidor)
                s.flush()
                for d, ronda in enumerate(("base", "semana4", "semana8")):
                    momento = AHORA - timedelta(days=60 - 28 * d)
                    for juego, decision in (("dictador", {"da": k % 6}), ("ultimatum", {"oferta": 5, "minimo_aceptable": 3}),
                                            ("confianza", {"envia": 4, "devuelve": {"12": 4}}),
                                            ("bienes_publicos", {"aporta": 6})):
                        s.add(m.DecisionConfianza(servidor_id=servidor.id, ronda=ronda, juego=juego, decision=decision,
                                                  creado=momento))
                s.add(m.InicioPractica(servidor_id=servidor.id, origen="boton_normal", creado=AHORA - timedelta(days=40)))
                # Su práctica completada sale de su perfil: 2 eventos entre la base y la semana 4 y 1 después.
                perfil = m.Perfil(id=uuid.uuid4(), correo=f"real{k}@ejemplo.test", rol="usuario", servidor_id=servidor.id)
                s.add(perfil)
                for dias, tipo in ((50, "juego_completado"), (45, "respuesta_pregunta"), (20, "respuesta_pregunta"),
                                   (40, "ingreso")):
                    s.add(m.Evento(perfil_id=perfil.id, tipo=tipo, datos={}, creado=AHORA - timedelta(days=dias)))
        s.commit()


# --- Siembra ---------------------------------------------------------------------------------------------------


def test_siembra_200_sinteticos_repartidos_y_marcados(sembrada):
    sintetico = m.Servidor.sintetico.is_(True)
    assert contar(sembrada, m.Servidor, sintetico) == 200
    assert contar(sembrada, m.Servidor, sintetico, m.Servidor.pop_up_asignado.is_(True)) == 100
    with Session(sembrada) as s:
        por_entidad = Counter(s.scalars(select(m.Servidor.entidad_id).where(sintetico)))
        canales = Counter(s.scalars(select(m.Servidor.canal).where(sintetico)))
        alias = list(s.scalars(select(m.Servidor.alias).where(sintetico)))
    assert sorted(por_entidad.values()) == [40] * 5
    assert set(canales) == {"ventanilla", "telefono", "digital"}
    assert all(a.startswith("Jugador sintético ") for a in alias)
    # 3 rondas × 4 juegos por persona, todas marcadas; un resultado por decisión.
    assert contar(sembrada, m.DecisionConfianza) == 2400
    assert contar(sembrada, m.DecisionConfianza, m.DecisionConfianza.sintetico.is_(False)) == 0
    assert contar(sembrada, m.ResultadoConfianza) == 2400
    assert contar(sembrada, m.ConsentimientoConfianza) == 200
    # Dominio de hoy en las 10 habilidades y fotos de las 3 rondas.
    assert contar(sembrada, m.Dominio) == 200 * 10
    assert contar(sembrada, m.FotoDominio) == 200 * 10 * 3
    # Práctica completada (D): eventos sin perfil, marcados como sintéticos; menos sesiones que inicios.
    with Session(sembrada) as s:
        eventos = s.execute(select(m.Evento.perfil_id, m.Evento.tipo, m.Evento.datos)).all()
        sesiones_iniciadas = s.scalar(select(func.count()).select_from(m.InicioPractica))
    assert eventos and all(e.perfil_id is None and e.datos["sintetico"] is True for e in eventos)
    assert {e.tipo for e in eventos} == {"juego_completado", "respuesta_pregunta"}
    juegos = sum(1 for e in eventos if e.tipo == "juego_completado")
    assert juegos < sesiones_iniciadas  # no todo inicio termina en una práctica completa


def test_la_invitacion_sube_la_practica_y_solo_los_invitados_llegan_por_el_pop_up(sembrada):
    with Session(sembrada) as s:
        filas = s.execute(
            select(m.Servidor.pop_up_asignado, m.InicioPractica.origen, func.count())
            .join(m.InicioPractica, m.InicioPractica.servidor_id == m.Servidor.id)
            .group_by(m.Servidor.pop_up_asignado, m.InicioPractica.origen)
        ).all()
    conteo = {(z, origen): n for z, origen, n in filas}
    assert conteo.get((False, "popup_random"), 0) == 0
    assert conteo[(True, "popup_random")] > 0
    invitados = conteo[(True, "popup_random")] + conteo[(True, "boton_normal")]
    assert invitados > 1.2 * conteo[(False, "boton_normal")]


def test_los_resultados_son_coherentes_con_las_reglas(sembrada):
    with Session(sembrada) as s:
        filas = s.execute(
            select(m.DecisionConfianza.id, m.DecisionConfianza.juego, m.DecisionConfianza.servidor_id,
                   m.ResultadoConfianza.fichas, m.ResultadoConfianza.detalle, m.ResultadoConfianza.contrapartes)
            .join(m.ResultadoConfianza, m.ResultadoConfianza.decision_id == m.DecisionConfianza.id)
        ).all()
        entidad = dict(s.execute(select(m.Servidor.id, m.Servidor.entidad_id)).all())
        servidor_de = dict(s.execute(select(m.DecisionConfianza.id, m.DecisionConfianza.servidor_id)).all())
    por_id = {f.id: f for f in filas}
    de_otra_entidad = 0
    for f in filas:
        assert f.fichas >= 0 and f.detalle["sintetico"] is True
        de_otra_entidad += all(entidad[servidor_de[c]] != entidad[f.servidor_id] for c in f.contrapartes)
        if f.juego == "bienes_publicos":
            assert len(f.contrapartes) == 3
            assert f.detalle["logrado"] == (f.detalle["total"] >= 20)
            reparto = f.detalle["total"] * 2 // 4 if f.detalle["logrado"] else 0
            assert f.fichas == 10 - f.detalle["aporte"] + reparto
            continue
        (otra,) = f.contrapartes
        pareja = f.fichas + por_id[otra].fichas
        if f.juego == "dictador":
            assert pareja == 10
        elif f.juego == "ultimatum":
            assert pareja == (10 if f.detalle["aceptada"] else 0)
        else:  # confianza: 10 + 10 fichas, más lo que se triplicó
            assert pareja == 20 + 2 * f.detalle["enviado"]
            assert f.detalle["recibido"] == 3 * f.detalle["enviado"]
    assert de_otra_entidad / len(filas) > 0.95  # se empareja con personas de otra entidad


def test_sembrar_dos_veces_deja_los_mismos_200():
    motor = base_nueva()
    primeros = sembrar(motor)
    segundos = sembrar(motor)
    assert [j.id for j in primeros] == [j.id for j in segundos]
    assert [j.decisiones for j in primeros] == [j.decisiones for j in segundos]
    assert contar(motor, m.Servidor) == 200 and contar(motor, m.DecisionConfianza) == 2400
    assert contar(motor, m.ResultadoConfianza) == 2400 and contar(motor, m.Dominio) == 2000


def test_borrar_quita_solo_los_sinteticos():
    motor = base_nueva()
    sembrar(motor, n=40)
    agregar_reales(motor, {"Secretaría de Salud": 2})
    with Session(motor) as s:
        assert sembrador.borrar(s) == 40
        s.commit()
    assert contar(motor, m.Servidor) == 2
    assert contar(motor, m.DecisionConfianza) == 2 * 12
    assert contar(motor, m.InicioPractica) == 2
    assert contar(motor, m.Evento) == 2 * 4  # los de las personas reales siguen
    assert contar(motor, m.ResultadoConfianza) == contar(motor, m.Dominio) == contar(motor, m.FotoDominio) == 0


def test_el_script_no_siembra_en_una_base_remota_sin_permiso(capsys):
    assert sembrador.main(["--url", "postgresql://u:p@db.ejemplo.test:5432/postgres"]) == 1
    assert "--produccion" in capsys.readouterr().out


def test_el_script_siembra_y_borra_en_sqlite(tmp_path, capsys):
    url = f"sqlite:///{tmp_path / 'demo.db'}"
    assert sembrador.main(["--url", url, "--crear-tablas", "--n", "60"]) == 0
    salida = capsys.readouterr().out
    assert "60 jugadores sintéticos: 30 con invitación" in salida
    assert sembrador.main(["--url", url, "--borrar"]) == 0
    assert "Sintéticos borrados: 60." in capsys.readouterr().out


# --- Panel -----------------------------------------------------------------------------------------------------


def test_el_panel_cumple_el_contrato_y_avisa_que_es_sintetico(panel):
    validar("impacto_panel", panel)
    assert panel["datos_sinteticos"] is True and panel["aviso"] == "Datos sintéticos de demostración"
    assert panel["personas"] == {"total": 200, "sinteticas": 200, "reales": 0}
    assert [g["nombre"] for g in panel["indices"]][0] == "Todas las entidades"
    assert len(panel["indices"]) == 6
    todas = panel["indices"][0]["rondas"]
    assert [r["ronda"] for r in todas] == ["base", "semana4", "semana8"] and todas[0]["n"] == 200
    # La prosocialidad y el dominio suben de la base a la semana 8; la práctica se acumula.
    assert todas[2]["valores"]["prosocialidad"] > todas[0]["valores"]["prosocialidad"]
    assert todas[2]["valores"]["dominio"] > todas[1]["valores"]["dominio"] > todas[0]["valores"]["dominio"]
    assert todas[0]["valores"]["practica"] == 0 and todas[2]["valores"]["practica"] > todas[1]["valores"]["practica"]


def test_los_invitados_practican_mas(panel):
    semana8 = next(c for c in panel["comparacion"] if c["ronda"] == "semana8")
    assert semana8["z1"]["n"] == semana8["z0"]["n"] == 100
    assert semana8["z1"]["valores"]["practica"] > semana8["z0"]["valores"]["practica"] + 5


@pytest.mark.parametrize(
    "resultado, verdadero",
    [
        ("prosocialidad", sembrador.EFECTO_PROSOCIALIDAD),
        ("confianza_neta", sembrador.EFECTO_CONFIANZA_NETA),
        ("dominio", sembrador.EFECTO_DOMINIO),
    ],
)
def test_el_2sls_recupera_el_efecto_sembrado(panel, resultado, verdadero):
    e = next(x for x in panel["estimaciones"] if x["resultado"] == resultado and x["ronda"] == "semana8")
    assert e["estado"] == "listo" and e["n"] == 200 and e["n_z1"] == e["n_z0"] == 100
    assert e["verdadero"]["efecto"] == verdadero
    assert e["efecto"]["ic_bajo"] < verdadero < e["efecto"]["ic_alto"]
    assert e["efecto"]["ic_bajo"] > 0  # se ve el efecto
    # El ITT (lo principal) también cubre su verdadero: efecto por práctica × diferencia de práctica.
    assert e["verdadero"]["itt"] == pytest.approx(verdadero * e["diferencia_practica"], rel=1e-3)
    assert e["itt"]["ic_bajo"] < e["verdadero"]["itt"] < e["itt"]["ic_alto"]
    assert e["f_primera_etapa"] > 10  # instrumento fuerte
    assert e["mco"]["valor"] > e["efecto"]["valor"]  # el MCO se lleva lo de la motivación


def test_poder_y_atricion(panel):
    assert panel["simulacion"] is True
    poder = {r["resultado"]: r for r in panel["poder"]["resultados"]}
    pro = poder["prosocialidad"]
    import math

    # (1,96 + 0,84) · √(1 / (0,5 · 0,5 · 200)) · √(1 − R²)
    esperado = (1.959964 + 0.841621) * math.sqrt(1 / (0.25 * 200)) * math.sqrt(1 - pro["r2_base"])
    assert pro["filas"][0] == {"n": 200, "mde_itt": pytest.approx(esperado, abs=2e-3),
                               "mde_late": pytest.approx(esperado / pro["diferencia_practica"], abs=1e-3)}
    assert [f["n"] for f in pro["filas"]] == [200, 500, 1000]
    assert pro["filas"][0]["mde_itt"] > pro["filas"][1]["mde_itt"] > pro["filas"][2]["mde_itt"]
    assert panel["atricion"][1] == {
        "ronda": "semana8",
        "z1": {"base": 100, "con_ronda": 100, "atricion": 0.0, "pequeno": False},
        "z0": {"base": 100, "con_ronda": 100, "atricion": 0.0, "pequeno": False},
    }


def test_distribucion_cuenta_las_fichas_de_todos(panel):
    assert len(panel["distribucion"]) == 5 * 3
    for d in panel["distribucion"]:
        assert d["n"] == 200 and sum(d["conteos"]) == 200


def test_gemelos_por_entidad_y_canal(panel):
    por_entidad = {g["grupo"]: g for g in panel["gemelos"]["por_entidad"]}
    assert len(por_entidad) == 5
    # Movilidad y Hacienda se sembraron parecidas; Salud y Educación también.
    assert por_entidad["Secretaría de Movilidad"]["gemelo"] == "Secretaría de Hacienda"
    assert por_entidad["Secretaría de Hacienda"]["gemelo"] == "Secretaría de Movilidad"
    assert por_entidad["Secretaría de Salud"]["gemelo"] == "Secretaría de Educación"
    assert {g["grupo"] for g in panel["gemelos"]["por_canal"]} == {"Ventanilla", "Teléfono", "Digital"}


def test_ningun_dato_de_una_persona_sale_en_el_panel(sembrada, panel):
    texto = json.dumps(panel, ensure_ascii=False)
    with Session(sembrada) as s:
        ids = [str(i) for i in s.scalars(select(m.Servidor.id))]
    assert "Jugador sintético" not in texto
    assert not any(i in texto or i.replace("-", "") in texto for i in ids)


def test_grupos_de_menos_de_10_salen_sin_numeros():
    motor = base_nueva()
    agregar_reales(motor, {"Secretaría de Salud": 12, "Secretaría de Hacienda": 3})
    with Session(motor) as s:
        p = construir_panel(datos.cargar(s, "reales"), "reales", AHORA)
    validar("impacto_panel", p)
    assert p["datos_sinteticos"] is False and p["aviso"] is None and p["simulacion"] is False
    assert p["poder"]["estado"] == "insuficiente"
    assert all(a["z1"]["pequeno"] and a["z0"]["pequeno"] for a in p["atricion"])
    # D de una persona real: sus eventos de práctica completada (por su perfil), no los inicios ni el ingreso.
    salud = next(g for g in p["indices"] if g["nombre"] == "Secretaría de Salud")["rondas"]
    assert [r["valores"]["practica"] for r in salud] == [0.0, 2.0, 3.0]
    grupos = {g["nombre"]: g["rondas"][0] for g in p["indices"]}
    assert grupos["Todas las entidades"]["n"] == 15
    assert grupos["Secretaría de Salud"]["n"] == 12 and grupos["Secretaría de Salud"]["valores"] is not None
    assert grupos["Secretaría de Hacienda"] == {"ronda": "base", "n": None, "pequeno": True, "valores": None}
    # 15 personas no alcanzan para el 2SLS (mínimo 20), y con 7 y 8 por lado del sorteo, tampoco.
    assert {e["estado"] for e in p["estimaciones"]} == {"insuficiente"}
    # Sin fotos del dominio, la semana 4 no se sabe (su última ronda es la 8): esa estimación no tiene a nadie.
    n = {(e["resultado"], e["ronda"]): e["n"] for e in p["estimaciones"]}
    assert n.pop(("dominio", "semana4")) is None
    assert set(n.values()) == {15}
    # Un solo grupo grande: nadie con quién compararlo.
    entidades = {g["grupo"]: g for g in p["gemelos"]["por_entidad"]}
    assert entidades["Secretaría de Salud"]["gemelo"] is None and entidades["Secretaría de Salud"]["n"] == 12
    assert entidades["Secretaría de Hacienda"]["pequeno"] is True and entidades["Secretaría de Hacienda"]["n"] is None
    # Z=1 y Z=0 tienen 7 y 8 personas: grupos pequeños.
    assert all(c["z1"]["pequeno"] and c["z0"]["pequeno"] for c in p["comparacion"])


def test_sin_jugadores_todo_sale_vacio_o_pequeno():
    motor = base_nueva()
    with Session(motor) as s:
        p = construir_panel(datos.cargar(s), "todos", AHORA)
    validar("impacto_panel", p)
    assert p["personas"] == {"total": 0, "sinteticas": 0, "reales": 0}
    assert all(r["pequeno"] for g in p["indices"] for r in g["rondas"])
    assert p["gemelos"] == {"por_entidad": [], "por_canal": []}


def test_dominio_y_practica_de_una_persona_sin_fotos():
    base = datetime(2026, 10, 1, tzinfo=UTC)
    persona = datos.Persona(
        id=uuid.uuid4(), entidad=None, canal=None, z=True, sintetico=False,
        decisiones={"base": {}, "semana4": {}},
        momentos={"base": base, "semana4": base + timedelta(days=28)},
        practicas=[base - timedelta(days=1), base + timedelta(days=1), base + timedelta(days=27), base + timedelta(days=40)],
        dominio={"empatia": 0.9},
    )
    assert dominio_en(persona, "base") == pytest.approx(0.30)  # la base se juega antes de practicar
    assert dominio_en(persona, "semana4") == pytest.approx((0.9 + 0.30 * 9) / 10)  # su última ronda: el de hoy
    assert dominio_en(persona, "semana8") is None
    assert practica_hasta(persona, "base") == 0
    assert practica_hasta(persona, "semana4") == 2  # ni la de antes de la base ni la de después de la ronda
    assert practica_hasta(persona, "semana8") is None


def test_gemelos_unen_a_los_grupos_parecidos():
    def grupo(nombre, n, escala):
        return Grupo(nombre, n, {v: escala * (k + 1) for k, v in enumerate(VARIABLES)})

    salida = {g["grupo"]: g for g in gemelos([grupo("A", 20, 1.0), grupo("B", 30, 1.05), grupo("C", 15, 3.0),
                                              grupo("D", 9, 1.0)], minimo=10)}
    assert salida["A"]["gemelo"] == "B" and salida["B"]["gemelo"] == "A"
    assert salida["A"]["similitud"] > 0.9
    assert salida["D"] == {"grupo": "D", "n": None, "pequeno": True, "gemelo": None, "similitud": None,
                           "parecidos": [], "diferencias": []}
    validar("impacto_gemelos", {"por_entidad": list(salida.values()), "por_canal": []})


# --- Rutas -----------------------------------------------------------------------------------------------------


def test_sin_token_401(cliente):
    r = cliente.get("/v1/admin/impacto")
    assert r.status_code == 401 and r.json()["error"]["codigo"] == "NO_AUTENTICADO"
    assert cliente.get("/v1/admin/impacto/csv").status_code == 401


def test_un_usuario_no_ve_el_panel_403(cliente):
    como(USUARIA)
    r = cliente.get("/v1/admin/impacto")
    assert r.status_code == 403 and r.json()["error"]["codigo"] == "SIN_PERMISO"
    assert cliente.get("/v1/admin/impacto/csv").status_code == 403


@pytest.mark.parametrize("perfil", [ADMIN, ADMIN_DEMO])
def test_el_admin_y_la_demo_ven_el_panel(cliente, perfil):
    como(perfil)
    r = cliente.get("/v1/admin/impacto")
    assert r.status_code == 200, r.text
    validar("impacto_panel", r.json())
    assert r.json()["datos_sinteticos"] is True


def test_fuente_filtra_y_valida(cliente):
    como(ADMIN)
    reales = cliente.get("/v1/admin/impacto?fuente=reales").json()
    assert reales["fuente"] == "reales" and reales["personas"]["total"] == 0 and reales["datos_sinteticos"] is False
    assert cliente.get("/v1/admin/impacto?fuente=sinteticos").json()["personas"]["sinteticas"] == 200
    r = cliente.get("/v1/admin/impacto?fuente=otra")
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "VALIDACION"


def test_csv_con_los_agregados(cliente):
    como(ADMIN_DEMO)
    r = cliente.get("/v1/admin/impacto/csv")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert "impacto_agregados.csv" in r.headers["content-disposition"]
    lineas = r.text.lstrip("﻿").splitlines()
    assert lineas[0] == "seccion,grupo,ronda,medida,valor,n,detalle,datos"
    assert all(linea.endswith(",Datos sintéticos de demostración") for linea in lineas[1:])
    assert any(linea.startswith("estimacion,prosocialidad,semana8,efecto.valor,") for linea in lineas)
    assert any(linea.startswith("gemelos,Secretaría de Movilidad,,similitud,") for linea in lineas)
    assert "Jugador sintético" not in r.text

"""Opcional: las rutas del usuario con preguntas y el motor contra un Postgres LOCAL con pgvector (HAC-25).

Se salta si no hay PRUEBA_DATABASE_URL (en la CI no la hay). Con el docker-compose del repo:

    PRUEBA_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres \
        .venv/bin/pytest tests/test_preguntas_usuario_integracion.py

Usa la base temporal de `test_practica_integracion.py` (migraciones, contenido, servidores y perfiles) y le agrega
preguntas de los ejemplos de contratos/. Solo se reemplazan `usuario_actual`, la fecha y el reloj.
"""

import copy
import json
import uuid
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, insert, text
from test_practica import ADMIN, AUTOEVALUACION, OTRO, SIN_SERVIDOR, USUARIO, error, ok
from test_practica_integracion import SERVIDOR_USUARIO, URL, _filas, base  # noqa: F401 (base es un fixture)
from test_preguntas_usuario import ALTERADO_P1, ALTERADO_P4, BORRADOR, HORARIOS, ejemplo

from app.auth import usuario_actual
from app.db.modelos import Pregunta
from app.main import app
from app.motor.bkt import actualizar_bkt, para_guardar
from app.motor.servicio import ahora_utc
from app.routers.practica import fecha_de_hoy

pytestmark = pytest.mark.skipif(not URL, reason="sin PRUEBA_DATABASE_URL (Postgres local con pgvector)")

AHORA = datetime(2026, 12, 12, 15, 0, tzinfo=UTC)
DIA = timedelta(days=1)


def _fila(p: dict) -> dict:
    """Una pregunta de los ejemplos (formato pregunta_admin) como fila de la tabla `preguntas`."""
    p = copy.deepcopy(p)
    return {
        "id": p["id"], "tipo": p["tipo"], "enunciado": p["enunciado"], "opciones": p["opciones"],
        "correcta": p["correcta"], "explicacion": p["explicacion"], "fuentes": p["fuentes"], "estado": p["estado"],
        "origen": p.get("origen", "semilla"), "grupo": p.get("grupo", "socioemocional"),
        "habilidad_id": p["habilidad"], "curso": p["curso"], "imagen": p.get("imagen"), "cita_verificada": True,
        "dificultad_b": p.get("dificultad_b", 0.0),
    }


@pytest.fixture
def reloj() -> dict:
    return {"ahora": AHORA, "perfil": USUARIO}


@pytest.fixture
def cliente(base: Engine, reloj) -> TestClient:  # noqa: F811
    with base.begin() as c:
        c.execute(insert(Pregunta.__table__), [_fila(p) for p in (ALTERADO_P1, HORARIOS, BORRADOR, ALTERADO_P4)])
    app.dependency_overrides[usuario_actual] = lambda: reloj["perfil"]
    app.dependency_overrides[fecha_de_hoy] = lambda: date(2026, 12, 12)
    app.dependency_overrides[ahora_utc] = lambda: reloj["ahora"]
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_siguiente_responder_y_dominio(cliente, base):  # noqa: F811
    assert ok(cliente.get("/v1/preguntas/siguiente"), "pregunta")["id"] == "ia-horarios"
    assert ok(cliente.post("/v1/preguntas/ia-horarios/respuesta", json={"elegida": 0}), "resultado_pregunta") == \
        ejemplo("resultado_pregunta.fallo")

    [(servidor_id, elegida, correcta, creada)] = _filas(
        base, "select servidor_id, elegida, correcta, creada from respuestas_preguntas")
    assert (servidor_id, elegida, correcta, creada) == (SERVIDOR_USUARIO, 0, False, AHORA)
    [(p, theta, intentos, dominada_en)] = _filas(
        base, "select p_dominio, theta, intentos, dominada_en from dominio where habilidad_id = 'gestion_peticiones'")
    assert round(p, 4) == para_guardar(actualizar_bkt(0.30, False)) and intentos == 1 and dominada_en is None
    assert theta == pytest.approx(-0.15)
    [(b, actualizada)] = _filas(
        base, "select dificultad_b, actualizada = creada from preguntas where id = 'ia-horarios'")
    assert b == pytest.approx(0.15) and actualizada  # el Elo no cuenta como edición
    [(perfil_id, tipo, datos, creado)] = _filas(base, "select perfil_id, tipo, datos, creado from eventos")
    assert (perfil_id, tipo, creado) == (USUARIO.id, "respuesta_pregunta", AHORA)
    assert datos["pregunta_id"] == "ia-horarios" and datos["correcta"] is False and datos["repaso_dias"] is None

    dominio = ok(cliente.get("/v1/dominio"), "dominio")["habilidades"]
    assert [h["id"] for h in dominio] == ["empatia", "gestion_peticiones", "lenguaje_claro", "manejo_conflicto"]
    assert dominio[1]["p_dominio"] == para_guardar(actualizar_bkt(0.30, False)) and dominio[1]["nivel"] == "aprendiendo"

    # Siguiente: manejo_conflicto sería la segunda habilidad nueva del día, así que va la que no tiene habilidad.
    assert ok(cliente.get("/v1/preguntas/siguiente"), "pregunta")["id"] == "alterado-p4"
    ok(cliente.post("/v1/preguntas/alterado-p4/respuesta", json={"elegida": 0}), "resultado_pregunta")
    error(cliente.get("/v1/preguntas/siguiente"), 404, "NO_ENCONTRADO")
    assert _filas(base, "select count(*) from dominio") == [(1,)]  # la sin habilidad no mueve el motor


def test_repetida_no_cuenta_y_errores_no_escriben(cliente, base, reloj):  # noqa: F811
    ok(cliente.post("/v1/preguntas/alterado-p1/respuesta", json={"elegida": 1}), "resultado_pregunta")
    reloj["ahora"] = AHORA + 6 * DIA
    ok(cliente.post("/v1/preguntas/alterado-p1/respuesta", json={"elegida": 0}), "resultado_pregunta")
    error(cliente.post(f"/v1/preguntas/{BORRADOR['id']}/respuesta", json={"elegida": 0}), 404, "NO_ENCONTRADO")
    error(cliente.post("/v1/preguntas/alterado-p4/respuesta", json={"elegida": 3}), 422, "VALIDACION")
    assert _filas(base, "select count(*) from respuestas_preguntas") == [(1,)]
    assert _filas(base, "select count(*) from eventos") == [(1,)]
    assert _filas(base, "select intentos from dominio") == [(1,)]
    reloj["perfil"] = ADMIN
    error(cliente.get("/v1/dominio"), 403, "SIN_PERMISO")


def test_repaso_de_90_dias(cliente, base):  # noqa: F811
    dominada_en = AHORA - 91 * DIA
    with base.begin() as c:
        c.execute(text("insert into dominio (servidor_id, habilidad_id, p_dominio, theta, intentos, dominada_en)"
                       " values (:s, 'gestion_peticiones', 0.97, 1.0, 12, :d),"
                       " (:s, 'manejo_conflicto', 0.4, 0, 3, null)"), {"s": SERVIDOR_USUARIO, "d": dominada_en})
        c.execute(text("insert into respuestas_preguntas (servidor_id, pregunta_id, elegida, correcta, creada)"
                       " values (:s, 'ia-horarios', 1, true, :t)"), {"s": SERVIDOR_USUARIO, "t": dominada_en + 8 * DIA})
    assert ok(cliente.get("/v1/preguntas/siguiente"), "pregunta")["id"] == "ia-horarios"  # el repaso va primero
    ok(cliente.post("/v1/preguntas/ia-horarios/respuesta", json={"elegida": 1}), "resultado_pregunta")
    [(repaso, correcta)] = _filas(base, "select (datos->>'repaso_dias')::int, (datos->>'correcta')::bool from eventos")
    assert (repaso, correcta) == (90, True)
    [(dominada,)] = _filas(base, "select dominada_en from dominio where habilidad_id = 'gestion_peticiones'")
    assert dominada == dominada_en  # no se mueve


def test_autoevaluacion_mueve_el_dominio(cliente, base):  # noqa: F811
    cuerpo = ok(cliente.get("/v1/casos/siguiente"), "caso")
    respuesta = ok(cliente.post("/v1/respuestas", json={"caso_id": cuerpo["id"], "texto": "Entiendo su molestia."}),
                   "respuesta_creada")
    ok(cliente.post(f"/v1/respuestas/{respuesta['respuesta_id']}/autoevaluacion", json=AUTOEVALUACION),
       "estado_juego")
    p = 0.30
    for acierto in (True, False, True, False):  # empatia 1, claridad 0,5, solucion 1, plazo 0
        p = actualizar_bkt(p, acierto)
    filas = _filas(base, "select habilidad_id, p_dominio, intentos from dominio where servidor_id = :s order by 1",
                   s=SERVIDOR_USUARIO)
    esperado = [(h, para_guardar(p), 4) for h in sorted(cuerpo["habilidades"])]
    assert [(h, round(x, 4), n) for h, x, n in filas] == esperado
    # Repetida: no cambia.
    ok(cliente.post(f"/v1/respuestas/{respuesta['respuesta_id']}/autoevaluacion", json=AUTOEVALUACION),
       "estado_juego")
    assert _filas(base, "select sum(intentos) from dominio") == [(4 * len(cuerpo["habilidades"]),)]


def test_usuario_sin_servidor_y_otra_persona(cliente, base, reloj):  # noqa: F811
    reloj["perfil"] = SIN_SERVIDOR
    ok(cliente.post("/v1/preguntas/alterado-p1/respuesta", json={"elegida": 1}), "resultado_pregunta")
    [(servidor_id, alias)] = _filas(
        base, "select s.id, s.alias from perfiles p join servidores s on s.id = p.servidor_id where p.id = :id",
        id=SIN_SERVIDOR.id)
    assert alias == "Ana"
    assert _filas(base, "select servidor_id from dominio") == [(servidor_id,)]
    reloj["perfil"] = OTRO
    assert {h["p_dominio"] for h in ok(cliente.get("/v1/dominio"), "dominio")["habilidades"]} == {0.3}
    assert ok(cliente.get("/v1/preguntas/siguiente"), "pregunta")["id"] == "ia-horarios"
    assert isinstance(servidor_id, UUID) and servidor_id != uuid.UUID(int=0)


def test_imagen_y_cuenta_demo(cliente, base, reloj):  # noqa: F811
    """La imagen sale tal como está en la base; la demo empieza varias habilidades el mismo día y repite al final."""
    with base.begin() as c:
        c.execute(text("update preguntas set imagen = cast(:i as jsonb) where id = 'ia-horarios'"),
                  {"i": json.dumps(ejemplo("imagen"))})
    reloj["perfil"] = USUARIO.model_copy(update={"es_demo": True})
    vistas = []
    for minuto in range(4):
        reloj["ahora"] = AHORA + timedelta(minutes=minuto)
        cuerpo = ok(cliente.get("/v1/preguntas/siguiente"), "pregunta")
        assert ("imagen" in cuerpo) == (cuerpo["id"] == "ia-horarios")
        vistas.append(cuerpo["id"])
        ok(cliente.post(f"/v1/preguntas/{cuerpo['id']}/respuesta", json={"elegida": 1}), "resultado_pregunta")
    assert vistas == ["ia-horarios", "alterado-p1", "alterado-p4", "ia-horarios"]
    assert cuerpo["imagen"] == ejemplo("imagen")
    assert _filas(base, "select count(*) from respuestas_preguntas") == [(4,)]
    assert _filas(base, "select intentos from dominio where habilidad_id = 'gestion_peticiones'") == [(2,)]

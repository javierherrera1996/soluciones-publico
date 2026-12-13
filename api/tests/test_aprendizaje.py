"""Panel de aprendizaje del admin (HAC-44): agregados de 10 personas o más, jugadores sintéticos marcados y CSV."""

import re
import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from test_practica import ADMIN, ADMIN_DEMO, USUARIO, error, ok

from app.auth import usuario_actual
from app.gamificacion.reglas import Actividad
from app.gamificacion.servicio import ahora_utc
from app.main import app
from app.panel import sinteticos as gen
from app.panel.agregados import (
    HabilidadInfo,
    Persona,
    dominio_por_dimension,
    dominio_por_habilidad,
    juegos,
    por_entidad,
    repasos,
    uso,
)
from app.panel.repositorio import RepositorioPanel, repositorio_panel

AHORA = datetime(2026, 12, 12, 15, 0, tzinfo=UTC)
HOY = date(2026, 12, 12)
HABILIDADES = [
    HabilidadInfo("empatia", "Empatía", "socioemocional"),
    HabilidadInfo("autocuidado", "Autocuidado", "socioemocional"),
    HabilidadInfo("lenguaje_claro", "Lenguaje claro", "tecnica"),
]
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def en(dia: date, minuto: int = 0) -> datetime:
    return datetime(dia.year, dia.month, dia.day, 15, minuto, tzinfo=UTC)


def personas(n: int, entidad: str | None = "Secretaría de Movilidad", sintetico: bool = False) -> list[Persona]:
    return [Persona(str(uuid.uuid4()), entidad, sintetico) for _ in range(n)]


# Agregados ----------------------------------------------------------------------------------------------


def test_uso_con_10_personas_y_grupo_pequeno_con_9():
    gente = personas(12)
    act = {p.clave: [Actividad("juego", en(HOY - timedelta(days=d)), juego="la_fila", momento="reto")
                     for d in range(3)] for p in gente[:10]}
    act[gente[10].clave] = [Actividad("juego", en(HOY), juego="pausa_activa")]  # la pausa no es práctica
    u = uso(gente, act, HOY)
    assert len(u.semanas) == 8 and u.semanas[-1].semana == date(2026, 12, 7)
    assert u.semanas[-1].personas_activas == 10 and not u.semanas[-1].pequeno
    assert u.semanas[0].pequeno and u.semanas[0].personas_activas is None
    m = u.activo_mensual
    assert (m.personas, m.personas_activas, m.porcentaje) == (12, 10, 83.3)
    assert m.habito_pct == 83.3 and m.racha_media == 3.0
    pocas = uso(gente[:9], act, HOY).activo_mensual
    assert pocas.pequeno and pocas.personas is None and pocas.porcentaje is None


def test_dominio_por_habilidad_y_por_dimension():
    gente = personas(10)
    dominios = {p.clave: {"empatia": (0.96 if i < 4 else 0.5, 3), "lenguaje_claro": (0.8, 2)}
                for i, p in enumerate(gente)}
    habilidades = {h.id: h for h in dominio_por_habilidad(gente, dominios, HABILIDADES)}
    assert habilidades["empatia"].personas == 10 and habilidades["empatia"].dominadas_pct == 40.0
    assert habilidades["empatia"].p_dominio == round((4 * 0.96 + 6 * 0.5) / 10, 3)
    assert habilidades["autocuidado"].pequeno and habilidades["autocuidado"].p_dominio is None
    assert habilidades["lenguaje_claro"].dimension == "tecnica"
    dimensiones = {d.id: d for d in dominio_por_dimension(gente, dominios, HABILIDADES)}
    # Socioemocional: promedio de empatía y autocuidado (sin practicar, P(L0) = 0,30).
    assert dimensiones["socioemocional"].p_dominio == round(((0.96 + 0.3) / 2 * 4 + (0.5 + 0.3) / 2 * 6) / 10, 3)
    assert dimensiones["tecnica"].p_dominio == 0.8
    assert dimensiones["estrategica"].pequeno  # nadie la practicó
    assert [d.nombre for d in dimensiones.values()] == ["Técnicas", "Socioemocionales", "Estratégicas"]


def test_practica_por_entidad_esconde_las_pequenas():
    gente = personas(10, "Secretaría de Salud") + personas(3, "Secretaría de Hacienda") + personas(10, None)
    act = {p.clave: [Actividad("pregunta", en(HOY), acierto=True)] * 2 for p in gente[:5]}
    dominios = {p.clave: {"empatia": (0.4, 1), "lenguaje_claro": (0.7, 1)} for p in gente}
    filas = {e.entidad: e for e in por_entidad(gente, act, dominios, HABILIDADES, HOY)}
    salud = filas["Secretaría de Salud"]
    assert (salud.personas, salud.activas_semana, salud.practicas_semana, salud.practicas_por_persona) == (10, 5, 10, 2.0)
    assert salud.habilidad_mas_debil == "Empatía"
    assert filas["Secretaría de Hacienda"].pequeno and filas["Secretaría de Hacienda"].personas is None
    assert list(filas)[-1] == "Sin entidad"


def test_recordacion_a_tres_meses():
    gente = personas(10)
    act = {p.clave: [Actividad("pregunta", en(HOY), acierto=i % 4 != 0, repaso_dias=90)] for i, p in enumerate(gente)}
    r = {x.dias: x for x in repasos(gente, act)}
    assert (r[90].respuestas, r[90].personas, r[90].aciertos_pct) == (10, 10, 70.0)
    assert r[1].pequeno and r[1].aciertos_pct is None


def test_juegos_mas_jugados_sin_medicion_y_con_pausa():
    gente = personas(10)
    act = {}
    for i, p in enumerate(gente):
        act[p.clave] = [Actividad("juego", en(HOY), juego="termometro", momento="reto"),
                        Actividad("juego", en(HOY, 1), juego="pausa_activa"),
                        Actividad("juego", en(HOY, 2), juego="termometro", momento="bonus"),
                        Actividad("juego", en(HOY, 3), juego="dictador")]
        if i < 2:
            act[p.clave].append(Actividad("juego", en(HOY, 4), juego="la_fila", momento="calentamiento"))
    lista = juegos(gente, act, HOY)
    assert [(j.juego, j.partidas, j.personas) for j in lista] == [
        ("termometro", 20, 10), ("pausa_activa", 10, 10), ("la_fila", None, None)
    ]
    assert lista[0].nombre == "Termómetro" and lista[1].tipo == "pausa" and lista[2].pequeno


# Jugadores sintéticos --------------------------------------------------------------------------------------


def test_la_historia_sintetica_es_determinista_y_no_pasa_del_reloj():
    clave = str(uuid.UUID(int=7))
    uno = gen.actividades(clave, AHORA)
    assert uno == gen.actividades(clave, AHORA)
    assert uno and all(a.creado <= AHORA for a in uno)
    assert gen.dominio(clave) == gen.dominio(clave)
    assert all(0 <= p <= 0.9999 and n > 0 for p, n in gen.dominio(clave).values())
    assert gen.entidad_para(clave, ["A", "B"]) in ("A", "B") and gen.entidad_para(clave, []) is None


# Rutas -------------------------------------------------------------------------------------------------------


@dataclass
class RepoPanelFalso:
    reales: list[Persona] = field(default_factory=list)
    falsos: list[Persona] = field(default_factory=list)
    act: dict[str, list[Actividad]] = field(default_factory=dict)
    dom: dict[str, dict[str, tuple[float, int]]] = field(default_factory=dict)

    def personas_reales(self):
        return list(self.reales)

    def sinteticos(self):
        return list(self.falsos)

    def entidades(self):
        return ["Secretaría de Movilidad", "Secretaría de Salud"]

    def habilidades(self):
        return list(HABILIDADES)

    def actividades(self, claves):
        return {c: self.act.get(c, []) for c in claves}

    def dominios(self, claves):
        return {c: self.dom[c] for c in claves if c in self.dom}

    def logros(self, claves):
        return {}

    def encuestas(self, claves):
        return {}


@pytest.fixture
def repo() -> RepoPanelFalso:
    falsos = [Persona(str(uuid.UUID(int=i + 1)), None, True) for i in range(60)]
    reales = personas(3)
    return RepoPanelFalso(reales=reales, falsos=falsos,
                          act={reales[0].clave: [Actividad("juego", en(HOY), juego="la_fila", momento="reto")]})


@pytest.fixture
def cliente(repo):
    app.dependency_overrides[usuario_actual] = lambda: ADMIN
    app.dependency_overrides[repositorio_panel] = lambda: repo
    app.dependency_overrides[ahora_utc] = lambda: AHORA
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_panel_con_sinteticos_marcados(cliente):
    panel = ok(cliente.get("/v1/panel/aprendizaje"), "aprendizaje_panel")
    assert panel["sinteticos"] == {"incluidos": True, "personas": 60, "aviso": "Datos sintéticos de demostración"}
    assert panel["minimo_grupo"] == 10
    assert panel["uso"]["activo_mensual"]["personas"] == 63
    assert {e["entidad"] for e in panel["entidades"]} <= {"Secretaría de Movilidad", "Secretaría de Salud"}
    assert panel["recordacion"]["dias"] == 90 and [r["dias"] for r in panel["repasos"]] == [1, 3, 7, 90]
    assert panel["juegos"] and all(j["tipo"] != "medicion" for j in panel["juegos"])
    assert not UUID_RE.search(cliente.get("/v1/panel/aprendizaje").text)  # nunca sale el id de nadie


def test_panel_sin_sinteticos_solo_personas_reales(cliente):
    panel = ok(cliente.get("/v1/panel/aprendizaje?sinteticos=excluir"), "aprendizaje_panel")
    assert panel["sinteticos"] == {"incluidos": False, "personas": 0, "aviso": None}
    m = panel["uso"]["activo_mensual"]
    assert m["pequeno"] and m["personas"] is None  # 3 personas reales: grupo pequeño
    assert all(h["pequeno"] for h in panel["habilidades"])
    error(cliente.get("/v1/panel/aprendizaje?sinteticos=otro"), 422, "VALIDACION")


def test_csv_con_aviso_y_grupos_pequenos(cliente):
    r = cliente.get("/v1/panel/aprendizaje.csv")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"]
    texto = r.content.decode("utf-8-sig")
    lineas = texto.splitlines()
    assert lineas[0] == "seccion,grupo,indicador,valor"
    assert lineas[1] == "aviso,,datos,Datos sintéticos de demostración"
    assert "uso,ultimos_30_dias,uso_activo_mensual_pct," in texto
    assert not UUID_RE.search(texto)
    solo_reales = cliente.get("/v1/panel/aprendizaje.csv?sinteticos=excluir").content.decode("utf-8-sig")
    assert "uso,ultimos_30_dias,personas_registradas,grupo pequeño" in solo_reales
    assert "Datos sintéticos" not in solo_reales


@pytest.mark.parametrize("perfil", [ADMIN, ADMIN_DEMO])
def test_los_admins_ven_el_panel(cliente, perfil):
    app.dependency_overrides[usuario_actual] = lambda: perfil
    ok(cliente.get("/v1/panel/aprendizaje"), "aprendizaje_panel")


def test_un_usuario_no_ve_el_panel(cliente):
    app.dependency_overrides[usuario_actual] = lambda: USUARIO
    error(cliente.get("/v1/panel/aprendizaje"), 403, "SIN_PERMISO")
    error(cliente.get("/v1/panel/aprendizaje.csv"), 403, "SIN_PERMISO")


def test_las_consultas_del_panel_compilan():
    from sqlalchemy.dialects import postgresql

    ejecutadas = []

    class Sesion:
        def execute(self, consulta):
            ejecutadas.append(str(consulta.compile(dialect=postgresql.dialect())))

            class R:
                def all(self):
                    return []

                def scalars(self):
                    return []

            return R()

    r = RepositorioPanel(Sesion())  # type: ignore[arg-type]
    r.personas_reales(), r.sinteticos(), r.entidades(), r.habilidades()
    r.actividades([str(uuid.uuid4())]), r.dominios([str(uuid.uuid4())])
    r.logros([str(uuid.uuid4())]), r.encuestas([str(uuid.uuid4())])
    texto = "\n".join(ejecutadas)
    assert "perfiles.rol = %(rol_1)s" in texto and "servidores.sintetico IS true" in texto
    assert "min(dominio.dominada_en)" in texto and "FROM encuesta_satisfaccion" in texto


# Indicadores oficiales ------------------------------------------------------------------------------------------


def test_indicadores_oficiales_con_sus_denominadores():
    from app.gamificacion.encuesta import RespuestaEncuesta
    from app.panel.agregados import es_recurrente, indicadores

    gente = personas(12)
    act = {}
    for i, p in enumerate(gente):
        dias = [HOY - timedelta(days=d) for d in range(0, 40, 2)] if i < 10 else [HOY - timedelta(days=60)]
        act[p.clave] = [Actividad("juego", en(d), juego="la_fila", momento="reto") for d in dias]
        act[p.clave].append(Actividad("pregunta", en(HOY - timedelta(days=60)), acierto=i % 2 == 0, repaso_dias=90))
    logros = {p.clave: HOY - timedelta(days=35) for p in gente}
    encuestas = {p.clave: [RespuestaEncuesta(en(HOY - timedelta(days=30)), 3, 3, 3),
                           RespuestaEncuesta(en(HOY), 4, 4, 3 + (i % 2))] for i, p in enumerate(gente)}
    uso_, recordacion, recurrentes, satisfaccion = indicadores(gente, act, logros, encuestas, HOY)
    assert (uso_.valor, uso_.denominador, uso_.denominador_texto) == (83.3, 12, "10 de 12 personas habilitadas")
    assert uso_.estado == "dato_real" and uso_.periodo == "Últimos 30 días"
    assert (recordacion.valor, recordacion.denominador) == (50.0, 12)
    assert (recurrentes.valor, recurrentes.denominador) == (83.3, 12)
    assert recurrentes.nota == "Definición propuesta, por acordar con la Secretaría."
    assert satisfaccion.unidad == "puntos" and satisfaccion.valor == round((4 + 4 + 3.5) / 3 - 3, 2)
    assert es_recurrente(HOY - timedelta(days=28), {HOY - timedelta(days=d) for d in (25, 18, 11, 4)})
    assert not es_recurrente(HOY - timedelta(days=28), {HOY - timedelta(days=d) for d in (25, 18, 4)})


def test_indicadores_pendientes_y_grupo_pequeno():
    from app.panel.agregados import indicadores

    vacios = indicadores([], {}, {}, {}, HOY)
    assert all(i.estado == "pendiente" and i.valor is None for i in vacios)
    pocos = personas(5, sintetico=True)
    uso_, *_, satisfaccion = indicadores(pocos, {}, {}, {}, HOY)
    assert uso_.pequeno and uso_.valor is None and uso_.estado == "sinteticos"
    assert uso_.denominador_texto == "menos de 10 personas"
    assert satisfaccion.estado == "pendiente"

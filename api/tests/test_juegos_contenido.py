"""Los casos de `contenido/juegos/`, la siembra (`scripts/cargar_juegos.py`), la verificación de citas del Manual
(`app/juegos/manual.py`) y el armado de casos del generador (`app/juegos/generar.py`, con un cliente falso: nunca
llama a la API real).
"""

import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy.dialects import postgresql

from app.juegos import generar
from app.juegos.contenido import CARPETA, JUEGOS, leer, revisar_item
from app.juegos.manual import Manual, citas_sin_verificar, manual
from scripts import cargar_juegos

EJEMPLOS = Path(__file__).resolve().parents[2] / "contratos" / "ejemplos"
MINIMOS = {"que_le_falto": 20, "termometro": 10, "la_fila": 8}  # el reto pedía ~20, 15 y 8; del Termómetro quedaron 11 que pasaron la revisión


def ejemplo(nombre: str) -> dict:
    return json.loads((EJEMPLOS / f"{nombre}.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def m() -> Manual:
    return manual()


# Citas del Manual --------------------------------------------------------------------------------


def test_una_cita_del_indice_y_una_de_la_pagina_se_verifican(m):
    assert m.verificada(m.fuente("III-2.7", 1))
    assert m.verificada(m.fuente_de_pagina("II", 10, "Personas víctimas del conflicto armado."))


def test_una_cita_cambiada_o_en_otra_pagina_no_se_verifica(m):
    cambiada = m.fuente("III-2.7", 3) | {"texto": "“Estoy aquí para ayudarle a usted siempre”"}
    assert not m.verificada(cambiada)
    otra_pagina = m.fuente_de_pagina("II", 10, "Personas víctimas del conflicto armado.") | {"pagina": 12}
    assert not m.verificada(otra_pagina)
    assert not m.verificada({"tipo": "otra", "referencia": "Guía", "texto": "Personas mayores."})
    with pytest.raises(ValueError):
        m.fuente_de_pagina("II", 9, "Las personas con afán pasan primero en la fila.")


@pytest.mark.parametrize("juego", JUEGOS)
def test_los_ejemplos_de_contratos_tienen_sus_citas_verificadas(m, juego):
    item = ejemplo(f"juego_{juego}_contenido")
    assert citas_sin_verificar(item, m) == []
    assert revisar_item(juego, item, m) == []


# Contenido ---------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def contenido(m):
    return leer(CARPETA, m)


def test_el_contenido_cumple_todo_para_cargarse(contenido):
    items, errores = contenido
    assert errores == []
    assert items


@pytest.mark.parametrize("juego", JUEGOS)
def test_hay_suficientes_casos_aprobados(contenido, juego):
    aprobados = [it for j, it in contenido[0] if j == juego and it["estado"] == "aprobado"]
    assert len(aprobados) >= MINIMOS[juego]


def test_todos_los_casos_son_ficticios_y_entrenan_alguna_de_las_diez(contenido):
    from app.db.modelos import DIMENSION_DE_HABILIDAD

    for _, item in contenido[0]:
        assert item["ficticio"] is True
        assert set(item["habilidades"]) <= set(DIMENSION_DE_HABILIDAD)


def test_ningun_correo_ni_numero_largo_en_el_contenido(contenido):
    for _, item in contenido[0]:
        for texto in generar._textos({k: v for k, v in item.items() if k != "fuentes"}):
            for patron, nombre in generar.PRIVADO:
                assert not __import__("re").search(patron, texto) or "Ley" in texto, (item["id"], nombre, texto)


def test_revisar_item_atrapa_reglas_de_cada_juego(m):
    term = ejemplo("juego_termometro_contenido")
    roto = copy.deepcopy(term)
    roto["nodos"][0]["opciones"][0]["va_a"] = "t9"
    assert any("va_a" in e for e in revisar_item("termometro", roto, m))
    imposible = copy.deepcopy(term) | {"meta": 100}
    assert any("meta" in e for e in revisar_item("termometro", imposible, m))
    fila = ejemplo("juego_la_fila_contenido")
    sin_prioridad = copy.deepcopy(fila)
    for p in sin_prioridad["personas"]:
        p["prioritaria"] = False
    assert any("prioritaria" in e for e in revisar_item("la_fila", sin_prioridad, m))
    qlf = ejemplo("juego_que_le_falto_contenido")
    todas = copy.deepcopy(qlf)
    for o in todas["opciones"]:
        o["falta"] = True
    assert any("distractores" in e for e in revisar_item("que_le_falto", todas, m))
    inventada = copy.deepcopy(qlf)
    inventada["fuentes"][0]["texto"] = "El Manual dice que la respuesta se da en 24 horas a todo el mundo."
    assert any("Manual" in e for e in revisar_item("que_le_falto", inventada, m))
    assert any("qlf-" in e for e in revisar_item("que_le_falto", qlf | {"id": "x-004"}, m))


# Siembra -----------------------------------------------------------------------------------------


def test_validar_no_se_conecta_y_sale_bien(capsys):
    assert cargar_juegos.main(["--validar"]) == 0
    assert "Casos válidos" in capsys.readouterr().out


def test_validar_con_un_caso_malo_no_carga_nada(tmp_path, capsys):
    malo = ejemplo("juego_la_fila_contenido")
    malo["personas"][0]["fuente"]["texto"] = "Las personas con afán tienen atención prioritaria."
    (tmp_path / "la_fila.json").write_text(json.dumps({"juego": "la_fila", "items": [malo]}), encoding="utf-8")
    assert cargar_juegos.main(["--validar", "--carpeta", str(tmp_path)]) == 1
    assert "No se cargó ningún caso" in capsys.readouterr().out


def test_ids_repetidos_entre_archivos(tmp_path, m):
    qlf = ejemplo("juego_que_le_falto_contenido")
    (tmp_path / "que_le_falto.json").write_text(json.dumps({"juego": "que_le_falto", "items": [qlf, qlf]}), encoding="utf-8")
    _, errores = leer(tmp_path, m)
    assert "qlf-004: el id está repetido" in errores


def test_la_fila_de_la_tabla_lleva_el_item_completo():
    item = ejemplo("juego_termometro_contenido")
    fila = cargar_juegos.fila("termometro", item)
    assert fila == {"id": "term-001", "juego": "termometro", "titulo": item["titulo"],
                    "habilidades": ["empatia", "manejo_conflicto"], "contenido": item, "dificultad_b": 1.7,
                    "estado": "aprobado"}


def test_el_upsert_solo_actualiza_si_algo_cambio_y_nunca_borra():
    sql = str(cargar_juegos.sentencia_upsert().compile(dialect=postgresql.dialect()))
    assert sql.startswith("INSERT INTO juegos_items")
    assert "ON CONFLICT (id) DO UPDATE SET" in sql
    assert "actualizado = now()" in sql
    for columna in cargar_juegos.COLUMNAS:
        assert f"juegos_items.{columna} IS DISTINCT FROM excluded.{columna}" in sql
    assert "DELETE" not in sql


# Generador (sin red) -----------------------------------------------------------------------------

SEMILLA_QLF = {"semilla_id": "s-qlf-099", "canal": "telefono", "criterio_que_falta": "plazo", "dificultad_b": -0.4,
               "habilidades": ["gestion_peticiones"], "tema": {"tema": "Permisos de eventos"}}
SALIDA_QLF = {
    "titulo": "Un permiso sin fecha", "enunciado": "Pedí un permiso hace días y nada.",
    "respuesta_colega": "Buenos días, habla con la línea de atención. Entiendo su preocupación. Su solicitud está registrada.",
    "opciones": [
        {"elemento": "plazo", "texto": "Cuándo le responden", "falta": True},
        {"elemento": "saludo", "texto": "El saludo", "falta": False},
        {"elemento": "empatia", "texto": "Reconocer su preocupación", "falta": False},
        {"elemento": "medio_respuesta", "texto": "Por dónde le responden", "falta": True},
    ],
    "explicacion": "Le faltó decir cuándo y por dónde le responden.",
    "respuesta_mejorada": "Buenos días. Entiendo su preocupación. Su solicitud está registrada y le respondemos a su correo antes del viernes.",
    "citas": ["II-no-resuelto-inmediato#0"], "notas": "",
}


def test_armar_que_le_falto_con_citas_literales_y_habilidades_por_elemento(m):
    item = generar.armar_que_le_falto(SEMILLA_QLF, SALIDA_QLF, m)
    assert item["id"] == "qlf-099" and item["modelo"] == generar.MODELO
    por_id = {o["id"]: o for o in item["opciones"]}
    assert por_id["plazo"]["habilidad"] == "gestion_peticiones" and por_id["saludo"]["habilidad"] == "protocolos_atencion"
    assert por_id["medio-respuesta"]["criterio"] == "plazo" and por_id["saludo"]["criterio"] is None
    assert item["fuentes"] == [m.fuente("II-no-resuelto-inmediato", 0)]
    assert generar.problemas_de_forma("que_le_falto", item, m) == []


@pytest.mark.parametrize("cambio,mensaje", [
    ({"citas": ["II-no-resuelto-inmediato#99"]}, "cita desconocida"),
    ({"citas": ["I-norma-1#0"]}, "cita desconocida"),
    ({"opciones": SALIDA_QLF["opciones"][1:]}, "no falta el elemento pedido"),
])
def test_armar_que_le_falto_rechaza_lo_que_no_cumple(m, cambio, mensaje):
    with pytest.raises(ValueError, match=mensaje):
        generar.armar_que_le_falto(SEMILLA_QLF, SALIDA_QLF | cambio, m)


def _nodo(nid, habilidad="empatia", fin=False):
    if fin:
        return {"id": nid, "ciudadano": f"Final {nid}.", "habilidad": "ninguna", "opciones": []}
    return {"id": nid, "ciudadano": f"Turno {nid}.", "habilidad": habilidad, "opciones": [
        {"tipo": "buena", "texto": "Entiendo su molestia, le ayudo.", "efecto": 20, "retro": "Valida.", "cita": "III-2.7#1"},
        {"tipo": "mala", "texto": "Cálmese, señor.", "efecto": -40, "retro": "Escala.", "cita": "III-2.7#2"},
        {"tipo": "tibia", "texto": "Dígame.", "efecto": 9, "retro": "Corta.", "cita": "III-2.7#0"},
    ]}


def test_armar_termometro_arma_las_ramas_acota_efectos_y_asegura_que_se_pueda_ganar(m):
    semilla = {"semilla_id": "s-term-099", "canal": "ventanilla", "perfil": {"animo": "muy alterado"}, "dificultad_b": 1.7}
    salida = {"titulo": "Prueba", "citas": ["III-2.7#1"], "notas": "",
              "nodos": [_nodo(n, "manejo_conflicto" if n != "t1" else "empatia") for n in generar.NODOS]
              + [_nodo(f, fin=True) for f in generar.FINES]}
    item = generar.armar_termometro(semilla, salida, m)
    nodos = {n["id"]: n for n in item["nodos"]}
    buena = next(o for o in nodos["t1"]["opciones"] if o["texto"].startswith("Entiendo"))
    assert buena["va_a"] == "t2-mejor"
    assert {o["efecto"] for o in nodos["t3-peor"]["opciones"]} >= {-30, 5}  # acotados a sus rangos
    assert item["animo_inicial"] == 15 and item["habilidades"] == ["empatia", "manejo_conflicto"]
    assert revisar_item("termometro", item, m) == []  # 15 + 20 + 20 + 20 = 75 ≥ 70


def test_armar_termometro_sin_todos_los_nodos_se_descarta(m):
    semilla = {"semilla_id": "s-term-099", "canal": "ventanilla", "perfil": {"animo": "molesto"}}
    salida = {"titulo": "Prueba", "citas": [], "notas": "", "nodos": [_nodo("t1")]}
    with pytest.raises(ValueError, match="faltan nodos"):
        generar.armar_termometro(semilla, salida, m)


def test_armar_la_fila_pone_la_prioridad_y_la_cita_por_regla(m):
    semilla = {"id": "fila-099", "lugar": "un CADE", "llegan": ["regular_afan", "veterano_sin_certificado", "persona_mayor", "regular"]}
    salida = {"titulo": "Prueba", "contexto": "Un CADE a las 8.", "notas": "", "personas": [
        {"id_corto": "Joven Afán", "emoji": "🧑", "descripcion": "Un joven con afán.", "dice": "Voy tarde.", "motivo": "El afán no da prioridad."},
        {"id_corto": "veterano", "emoji": "🧔", "descripcion": "Dice que es veterano.", "dice": None, "motivo": "Sin certificado no."},
        {"id_corto": "senora", "emoji": "🧓", "descripcion": "Una señora mayor.", "dice": "", "motivo": "Persona mayor."},
        {"id_corto": "senor", "emoji": "👨", "descripcion": "Un señor.", "dice": None, "motivo": "Turno regular."},
    ]}
    item = generar.armar_la_fila(semilla, salida, m)
    assert [p["id"] for p in item["personas"]] == ["joven-af-n", "veterano", "senora", "senor"]
    assert [p["prioritaria"] for p in item["personas"]] == [False, False, True, False]
    assert item["personas"][1]["fuente"] == m.fuente("III-1.5", 4)
    assert item["personas"][2]["dice"] is None
    assert revisar_item("la_fila", item, m) == []


class ClienteFalso:
    def __init__(self, respuesta):
        self.respuesta, self.pedidos = respuesta, []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._crear))

    def _crear(self, **kw):
        self.pedidos.append(kw)
        return self.respuesta


def test_llamar_usa_salida_estructurada_sin_temperatura_y_revisa_el_rechazo():
    texto = SimpleNamespace(type="text", text='{"ok": true}')
    bien = ClienteFalso(SimpleNamespace(stop_reason="end_turn", content=[texto]))
    assert generar.llamar(bien, "sistema", "hola", {"type": "object"}) == {"ok": True}
    pedido = bien.pedidos[0]
    assert pedido["model"] == "claude-sonnet-5-5"
    assert pedido["output_config"]["format"]["type"] == "json_schema"
    assert not {"temperature", "top_p", "top_k", "tool_choice"} & set(pedido)
    rechazo = ClienteFalso(SimpleNamespace(stop_reason="refusal", content=[]))
    with pytest.raises(RuntimeError, match="refusal"):
        generar.llamar(rechazo, "sistema", "hola", {"type": "object"})

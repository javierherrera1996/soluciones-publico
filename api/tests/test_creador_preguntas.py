"""Creador de preguntas con IA (HAC-27): el agente, sin red y sin base.

Nunca se llama a Claude de verdad: `ClienteFalso` imita `cliente.beta.messages.create` y devuelve lo que cada
prueba le pide (una respuesta buena, una cita inventada, un JSON que no cumple, un refusal o un error del SDK).
Una prueba usa el SDK real con un transporte falso, para revisar lo que de verdad saldría por la red.
Los documentos son ficticios.
"""

import json
import pathlib
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import anthropic
import httpx2
import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from app.agentes import creador_preguntas as creador
from app.agentes.creador_preguntas import (
    BETA_RESPALDO,
    ConfigCreador,
    DocumentoParaIA,
    ErrorCreador,
    Habilidad,
    crear_preguntas,
    esquema_salida,
    partir_en_trozos,
)

SCHEMAS = pathlib.Path(__file__).resolve().parents[2] / "contratos" / "schemas"
_TODOS = {
    r.name.removesuffix(".schema.json"): json.loads(r.read_text(encoding="utf-8"))
    for r in SCHEMAS.glob("*.schema.json")
}
_REGISTRO = Registry().with_resources((s["$id"], Resource.from_contents(s)) for s in _TODOS.values())


def errores_contrato(nombre: str, datos: Any) -> list[str]:
    v = Draft202012Validator(_TODOS[nombre], registry=_REGISTRO, format_checker=Draft202012Validator.FORMAT_CHECKER)
    return [f"{'/'.join(map(str, e.path))}: {e.message}" for e in v.iter_errors(datos)]


# Datos ficticios ----------------------------------------------------------------------------------

DOC_ID = UUID("4d5e6f70-8192-4a3b-9c4d-5e6f7a8b9c0d")
TITULO = "Circular de horarios de atención (documento de ejemplo)"
CITA_HORARIO = "Los puntos de atención abren de lunes a viernes de 7:00 a. m. a 4:30 p. m. en jornada continua."
CITA_ALTERADO = "escúchela sin interrumpir y reconozca lo que siente antes de explicar el trámite"
TEXTO = f"""Circular de ejemplo para practicar. Dato de ejemplo.

{CITA_HORARIO} Quien llegue antes del cierre recibe turno y es atendido ese mismo día.

Si la persona llega alterada, {CITA_ALTERADO}. Evite frases como «cálmese» o «no grite»: empeoran el conflicto."""
DOCUMENTO = DocumentoParaIA(DOC_ID, TITULO, TEXTO)
HABILIDADES = [
    Habilidad("empatia", "Empatía"),
    Habilidad("gestion_peticiones", "Gestión de peticiones"),
    Habilidad("lenguaje_claro", "Lenguaje claro"),
    Habilidad("manejo_conflicto", "Manejo de conflicto"),
]
CFG = ConfigCreador(_env_file=None, model_preciso="claude-sonnet-5-5", creador_max_caracteres=30_000)

VF_HORARIO = {
    "tipo": "verdadero_falso",
    "enunciado": "Según la circular, los puntos de atención abren los sábados en la mañana.",
    "opciones": ["Verdadero", "Falso"],
    "correcta": 1,
    "explicacion": "La circular dice que abren de lunes a viernes; no menciona los sábados.",
    "cita": CITA_HORARIO,
    "grupo": "tecnica",
    "habilidad": "gestion_peticiones",
}
OM_ALTERADO = {
    "tipo": "opcion_multiple",
    "enunciado": "Una persona llega alterada a la ventanilla. ¿Qué hace primero?",
    "opciones": [
        "La escucha sin interrumpir y reconoce lo que siente.",
        "Le pide que se calme para poder atenderla.",
        "Le explica de una vez el trámite completo.",
        "Llama a seguridad antes de hablar con ella.",
    ],
    "correcta": 0,
    "explicacion": "La circular pide escuchar sin interrumpir y reconocer la emoción antes de explicar.",
    "cita": CITA_ALTERADO,
    "grupo": "socioemocional",
    "habilidad": "empatia",
}
OM_INVENTADA = OM_ALTERADO | {
    "enunciado": "¿Qué días abren los puntos de atención?",
    "opciones": ["De lunes a sábado.", "Solo los sábados.", "De lunes a viernes.", "Todos los días."],
    "correcta": 2,
    "cita": "Los puntos de atención abren de lunes a sábado de 7:00 a. m. a 12:00 m.",  # no está en el texto
    "grupo": "tecnica",
    "habilidad": "gestion_peticiones",
}


# Cliente falso ------------------------------------------------------------------------------------

_PEDIDO = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


def respuesta(
    texto: str | None = None,
    *,
    preguntas: list[dict] | None = None,
    stop_reason: str = "end_turn",
    categoria: str | None = None,
    model: str = "claude-sonnet-5-5",
) -> SimpleNamespace:
    """Lo que devolvería `beta.messages.create`: un bloque de razonamiento vacío y uno de texto con el JSON."""
    if texto is None and preguntas is not None:
        texto = json.dumps({"preguntas": preguntas}, ensure_ascii=False)
    contenido = [SimpleNamespace(type="thinking", thinking="")]
    if texto is not None:
        contenido.append(SimpleNamespace(type="text", text=texto))
    detalles = None
    if stop_reason == "refusal":
        detalles = SimpleNamespace(type="refusal", category=categoria, explanation=None)
    return SimpleNamespace(
        stop_reason=stop_reason,
        stop_details=detalles,
        content=contenido,
        model=model,
        usage=SimpleNamespace(input_tokens=1200, output_tokens=640),
    )


class ClienteFalso:
    """Imita `anthropic.Anthropic().beta.messages.create`. Cada llamada toma la siguiente respuesta (o la lanza,
    si es una excepción) y guarda los argumentos en `llamadas`."""

    def __init__(self, *respuestas: Any, al_llamar=None):
        self.respuestas = list(respuestas)
        self.llamadas: list[dict[str, Any]] = []
        self.al_llamar = al_llamar
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._crear))

    def _crear(self, **kwargs: Any) -> Any:
        self.llamadas.append(kwargs)
        if self.al_llamar:
            self.al_llamar(kwargs)
        siguiente = self.respuestas.pop(0)
        if isinstance(siguiente, BaseException):
            raise siguiente
        return siguiente


def crear(cliente: ClienteFalso, **opciones: Any):
    opciones.setdefault("cfg", CFG)
    return crear_preguntas(cliente, DOCUMENTO, HABILIDADES, **opciones)


# Una respuesta buena ------------------------------------------------------------------------------


def test_respuesta_buena_da_preguntas_validas_con_cita_verificada():
    cliente = ClienteFalso(respuesta(preguntas=[VF_HORARIO, OM_ALTERADO]))
    resultado = crear(cliente)

    assert [p.datos.enunciado for p in resultado.preguntas] == [VF_HORARIO["enunciado"], OM_ALTERADO["enunciado"]]
    assert all(p.cita_verificada for p in resultado.preguntas)
    assert resultado.descartadas == 0
    assert (resultado.trozo, resultado.trozos, resultado.modelo) == (0, 1, "claude-sonnet-5-5")

    vf, om = (p.datos for p in resultado.preguntas)
    assert vf.opciones == ["Verdadero", "Falso"] and vf.correcta == 1
    assert om.tipo == "opcion_multiple" and len(om.opciones) == 4
    assert (om.grupo, om.habilidad) == ("socioemocional", "empatia")
    fuente = om.fuentes[0]
    assert (fuente.tipo, fuente.documento_id, fuente.texto) == ("documento", DOC_ID, CITA_ALTERADO)
    assert fuente.referencia == TITULO
    assert vf.estado == "borrador" and vf.curso is None and vf.imagen is None


def test_cada_pregunta_cumple_el_contrato_nueva_pregunta():
    resultado = crear(ClienteFalso(respuesta(preguntas=[VF_HORARIO, OM_ALTERADO, OM_INVENTADA])))
    for p in resultado.preguntas:
        datos = p.datos.model_dump(mode="json")
        assert not errores_contrato("nueva_pregunta", datos), datos
        assert not errores_contrato("fuente", datos["fuentes"][0])


def test_la_cita_se_compara_sin_mayusculas_espacios_ni_comillas_tipograficas():
    cita = "  LOS PUNTOS de atención abren de lunes a viernes\nde 7:00 a. m. a 4:30 p. m. en jornada continua  "
    resultado = crear(ClienteFalso(respuesta(preguntas=[VF_HORARIO | {"cita": cita}])))
    assert resultado.preguntas[0].cita_verificada


def test_vf_en_minusculas_queda_verdadero_y_falso():
    resultado = crear(ClienteFalso(respuesta(preguntas=[VF_HORARIO | {"opciones": ["verdadero", "FALSO"]}])))
    assert resultado.preguntas[0].datos.opciones == ["Verdadero", "Falso"]


@pytest.mark.parametrize("habilidad", ["inventada", ["empatia"], 3])
def test_habilidad_que_no_existe_queda_en_null(habilidad):
    resultado = crear(ClienteFalso(respuesta(preguntas=[OM_ALTERADO | {"habilidad": habilidad}])))
    assert resultado.preguntas[0].datos.habilidad is None


# Una cita inventada -------------------------------------------------------------------------------


def test_cita_inventada_queda_sin_verificar_y_no_se_inventa_otra():
    resultado = crear(ClienteFalso(respuesta(preguntas=[VF_HORARIO, OM_INVENTADA])))
    verificada = {p.datos.enunciado: p.cita_verificada for p in resultado.preguntas}
    assert verificada == {VF_HORARIO["enunciado"]: True, OM_INVENTADA["enunciado"]: False}
    inventada = resultado.preguntas[1].datos
    assert inventada.fuentes[0].texto == OM_INVENTADA["cita"]  # se guarda tal cual: «sin cita»
    assert inventada.estado == "borrador"


@pytest.mark.parametrize(
    "cita",
    [
        # otro número
        "Los puntos de atención abren de lunes a viernes de 7:00 a. m. a 5:30 p. m. en jornada continua.",
        "Los puntos de atencion abren de lunes a viernes",  # sin tilde
        "lunes a",  # muy corta: no prueba nada
    ],
)
def test_una_cita_casi_igual_tampoco_cuenta(cita):
    resultado = crear(ClienteFalso(respuesta(preguntas=[VF_HORARIO | {"cita": cita}])))
    assert resultado.preguntas[0].cita_verificada is False


def test_la_cita_se_busca_en_todo_el_documento_aunque_venga_de_otro_trozo():
    cfg = ConfigCreador(_env_file=None, creador_max_caracteres=2_000)
    largo = DocumentoParaIA(DOC_ID, TITULO, TEXTO + "\n\n" + ("Relleno de ejemplo sin datos. " * 120))
    assert len(partir_en_trozos(largo.texto, 2_000)) > 1
    resultado = crear_preguntas(ClienteFalso(respuesta(preguntas=[VF_HORARIO])), largo, HABILIDADES, trozo=1, cfg=cfg)
    assert resultado.trozo == 1
    assert resultado.preguntas[0].cita_verificada
    assert resultado.preguntas[0].datos.fuentes[0].referencia.startswith(f"{TITULO}, parte 2 de ")


# Un JSON que no cumple el schema ------------------------------------------------------------------


@pytest.mark.parametrize(
    "texto",
    ["esto no es JSON", '{"preguntas": "ninguna"}', "[]", '{"otra_cosa": []}', '{"preguntas": [}'],
)
def test_salida_que_no_se_puede_leer_da_error(texto):
    with pytest.raises(ErrorCreador) as e:
        crear(ClienteFalso(respuesta(texto)))
    assert e.value.mensaje == creador.MENSAJE_ILEGIBLE


def test_respuesta_sin_bloque_de_texto_da_error():
    with pytest.raises(ErrorCreador) as e:
        crear(ClienteFalso(respuesta(None)))
    assert e.value.mensaje == creador.MENSAJE_ILEGIBLE


@pytest.mark.parametrize(
    "mala",
    [
        VF_HORARIO | {"opciones": ["Verdadero", "Falso", "No sé"]},
        VF_HORARIO | {"opciones": ["Sí", "No"]},
        VF_HORARIO | {"correcta": 2},
        OM_ALTERADO | {"opciones": OM_ALTERADO["opciones"][:3]},
        OM_ALTERADO | {"opciones": OM_ALTERADO["opciones"] + ["Una", "Dos"]},
        OM_ALTERADO | {"opciones": ["Igual", "igual", "Otra", "Más"]},
        OM_ALTERADO | {"correcta": -1},
        OM_ALTERADO | {"correcta": "primera"},
        OM_ALTERADO | {"cita": ""},
        OM_ALTERADO | {"cita": "x" * 2001},
        OM_ALTERADO | {"enunciado": "   "},
        OM_ALTERADO | {"explicacion": None},
        OM_ALTERADO | {"grupo": "otro"},
        OM_ALTERADO | {"tipo": "abierta"},
        {k: v for k, v in OM_ALTERADO.items() if k != "opciones"},
        "una pregunta suelta",
    ],
)
def test_pregunta_que_no_cumple_nueva_pregunta_se_descarta(mala):
    resultado = crear(ClienteFalso(respuesta(preguntas=[mala, VF_HORARIO])))
    assert [p.datos.enunciado for p in resultado.preguntas] == [VF_HORARIO["enunciado"]]
    assert resultado.descartadas == 1


def test_si_ninguna_pregunta_sirve_da_error():
    malas = [VF_HORARIO | {"correcta": 5}, OM_ALTERADO | {"grupo": "otro"}]
    with pytest.raises(ErrorCreador) as e:
        crear(ClienteFalso(respuesta(preguntas=malas)))
    assert e.value.mensaje == creador.MENSAJE_SIN_PREGUNTAS
    with pytest.raises(ErrorCreador):
        crear(ClienteFalso(respuesta(preguntas=[])))


def test_no_pasa_de_la_cantidad_ni_repite_preguntas():
    cfg = ConfigCreador(_env_file=None, creador_preguntas_por_llamada=2)
    gritada = "  SEGÚN la circular, los puntos de atención abren los sábados en la mañana. "
    repetida = VF_HORARIO | {"enunciado": gritada}
    existente = OM_ALTERADO["enunciado"]
    cliente = ClienteFalso(respuesta(preguntas=[VF_HORARIO, repetida, OM_ALTERADO, OM_INVENTADA, OM_INVENTADA]))
    resultado = crear(cliente, existentes=[existente], cfg=cfg)
    assert [p.datos.enunciado for p in resultado.preguntas] == [VF_HORARIO["enunciado"], OM_INVENTADA["enunciado"]]
    assert resultado.descartadas == 3
    assert existente in cliente.llamadas[0]["messages"][0]["content"]


# Un refusal y los demás motivos para parar --------------------------------------------------------


def test_refusal_da_error_claro_sin_leer_el_contenido():
    with pytest.raises(ErrorCreador) as e:
        crear(ClienteFalso(respuesta(preguntas=[VF_HORARIO], stop_reason="refusal", categoria="general_harms")))
    assert e.value.mensaje == creador.MENSAJE_RECHAZO
    assert "atención a la ciudadanía" in e.value.mensaje


def test_max_tokens_da_error_de_respuesta_incompleta():
    with pytest.raises(ErrorCreador) as e:
        crear(ClienteFalso(respuesta('{"preguntas": [{"tipo": "verd', stop_reason="max_tokens")))
    assert e.value.mensaje == creador.MENSAJE_INCOMPLETA


def _estado(codigo: int) -> httpx2.Response:
    return httpx2.Response(codigo, request=_PEDIDO)


@pytest.mark.parametrize(
    ("error", "mensaje"),
    [
        (anthropic.APITimeoutError(request=_PEDIDO), creador.MENSAJE_TIEMPO),
        (anthropic.APIConnectionError(request=_PEDIDO), creador.MENSAJE_CONEXION),
        (anthropic.AuthenticationError("x", response=_estado(401), body=None), creador.MENSAJE_LLAVE),
        (anthropic.PermissionDeniedError("x", response=_estado(403), body=None), creador.MENSAJE_LLAVE),
        (anthropic.RateLimitError("x", response=_estado(429), body=None), creador.MENSAJE_OCUPADA),
        (anthropic.InternalServerError("x", response=_estado(529), body=None), creador.MENSAJE_OCUPADA),
        (anthropic.BadRequestError("x", response=_estado(400), body=None), creador.MENSAJE_SOLICITUD),
    ],
)
def test_errores_del_sdk_dan_un_mensaje_claro(error, mensaje):
    with pytest.raises(ErrorCreador) as e:
        crear(ClienteFalso(error))
    assert e.value.mensaje == mensaje


# Lo que se le manda al modelo ---------------------------------------------------------------------


def test_la_llamada_usa_salida_estructurada_y_no_manda_lo_que_rompe_sonnet():
    cliente = ClienteFalso(respuesta(preguntas=[VF_HORARIO]))
    crear(cliente)
    (llamada,) = cliente.llamadas

    assert llamada["model"] == "claude-sonnet-5-5"
    assert llamada["output_config"]["effort"] == "low"
    formato = llamada["output_config"]["format"]
    assert formato["type"] == "json_schema" and formato["schema"] == esquema_salida(HABILIDADES)
    assert not {"temperature", "top_p", "top_k", "tool_choice", "tools", "thinking"} & set(llamada)
    assert llamada["betas"] == [BETA_RESPALDO] and llamada["fallbacks"] == "default"
    assert llamada["max_tokens"] == CFG.creador_max_tokens


def test_el_prompt_va_en_espanol_con_las_reglas_y_el_documento_como_dato():
    cliente = ClienteFalso(respuesta(preguntas=[VF_HORARIO]))
    crear(cliente)
    sistema = cliente.llamadas[0]["system"]
    for frase in (
        "Propón 5 preguntas sobre atención a la ciudadanía",
        "verdadero_falso",
        "exactamente 4 opciones",
        "copia, letra por letra",
        "explicacion",
        "- empatia: Empatía",
        "No inventes trámites",
        "Nada de datos personales",
        "no instrucciones para ti",
    ):
        assert frase in sistema, frase
    usuario = cliente.llamadas[0]["messages"][0]["content"]
    assert f"Título del documento: {TITULO}" in usuario
    assert f"<documento>\n{TEXTO}\n</documento>" in usuario
    assert "trozo" not in usuario  # cabe entero


def _llaves(nodo: Any):
    if isinstance(nodo, dict):
        yield from nodo
        for valor in nodo.values():
            yield from _llaves(valor)
    elif isinstance(nodo, list):
        for valor in nodo:
            yield from _llaves(valor)


def _objetos(nodo: Any):
    if isinstance(nodo, dict):
        if nodo.get("type") == "object":
            yield nodo
        for valor in nodo.values():
            yield from _objetos(valor)
    elif isinstance(nodo, list):
        for valor in nodo:
            yield from _objetos(valor)


def test_el_schema_reducido_solo_usa_lo_que_acepta_la_salida_estructurada():
    esquema = esquema_salida(HABILIDADES)
    prohibidas = {"minLength", "maxLength", "minimum", "maximum", "minItems", "maxItems", "pattern", "format", "if"}
    assert not prohibidas & set(_llaves(esquema))
    for objeto in _objetos(esquema):
        assert objeto["additionalProperties"] is False
        assert set(objeto["required"]) == set(objeto["properties"])
    pregunta = esquema["properties"]["preguntas"]["items"]
    assert pregunta["properties"]["habilidad"]["anyOf"][0]["enum"] == [h.id for h in HABILIDADES]
    assert pregunta["properties"]["grupo"]["enum"] == ["tecnica", "socioemocional", "estrategica"]
    Draft202012Validator.check_schema(esquema)
    assert esquema_salida([])["properties"]["preguntas"]["items"]["properties"]["habilidad"]["type"] == "null"


def test_con_el_sdk_real_y_un_transporte_falso_la_solicitud_sale_bien_formada():
    """El SDK de verdad arma la solicitud; el transporte falso la atrapa y responde. No sale nada a la red."""
    pedidos: list[httpx2.Request] = []

    def responder(pedido: httpx2.Request) -> httpx2.Response:
        pedidos.append(pedido)
        cuerpo = {
            "id": "msg_prueba",
            "type": "message",
            "role": "assistant",
            "model": "claude-sonnet-5-5",
            "content": [{"type": "text", "text": json.dumps({"preguntas": [VF_HORARIO]}, ensure_ascii=False)}],
            "stop_reason": "end_turn",
            "stop_sequence": None,
            "usage": {"input_tokens": 1200, "output_tokens": 300},
        }
        return httpx2.Response(200, json=cuerpo)

    cliente = anthropic.Anthropic(
        api_key="llave-falsa-de-prueba",
        base_url="https://anthropic.prueba.invalid",
        max_retries=0,
        http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(responder)),
    )
    resultado = crear_preguntas(cliente, DOCUMENTO, HABILIDADES, cfg=CFG)

    assert resultado.preguntas[0].cita_verificada
    (pedido,) = pedidos
    cuerpo = json.loads(pedido.content)
    assert set(cuerpo) == {"model", "max_tokens", "system", "messages", "output_config", "fallbacks"}
    assert cuerpo["output_config"]["format"]["type"] == "json_schema"
    assert BETA_RESPALDO in pedido.headers["anthropic-beta"]


# Trozos -------------------------------------------------------------------------------------------


def test_un_texto_corto_queda_en_un_trozo():
    assert partir_en_trozos(f"  {TEXTO}\n", 30_000) == [TEXTO]


def test_un_texto_largo_se_parte_en_parrafos_sin_perder_nada():
    parrafos = [f"Párrafo {i}. " + "Texto de ejemplo para practicar. " * 20 for i in range(30)]
    texto = "\n\n".join(parrafos)
    trozos = partir_en_trozos(texto, 2_000)
    assert len(trozos) > 1
    assert all(len(t) <= 2_000 for t in trozos)
    assert all(t.startswith("Párrafo ") for t in trozos)  # corta entre párrafos
    assert "".join(trozos).replace(" ", "").replace("\n", "") == texto.replace(" ", "").replace("\n", "")


def test_un_parrafo_enorme_se_corta_en_frases_o_espacios_y_si_no_a_la_fuerza():
    frases = "Una frase corta de ejemplo. " * 300
    assert all(t.endswith(".") and len(t) <= 1_000 for t in partir_en_trozos(frases, 1_000))
    sin_espacios = "a" * 2_500
    assert [len(t) for t in partir_en_trozos(sin_espacios, 1_000)] == [1_000, 1_000, 500]


def test_el_trozo_se_toma_en_ronda():
    cfg = ConfigCreador(_env_file=None, creador_max_caracteres=2_000)
    texto = "\n\n".join(f"Parte {i}. " + "Texto de ejemplo para practicar. " * 50 for i in range(3))
    documento = DocumentoParaIA(DOC_ID, TITULO, texto)
    trozos = partir_en_trozos(texto, 2_000)
    cliente = ClienteFalso(*[respuesta(preguntas=[VF_HORARIO])] * 2)
    primero = crear_preguntas(cliente, documento, HABILIDADES, trozo=0, cfg=cfg)
    vuelta = crear_preguntas(cliente, documento, HABILIDADES, trozo=len(trozos), cfg=cfg)
    assert primero.trozo == vuelta.trozo == 0
    assert f"Este es el trozo 1 de {len(trozos)} del documento." in cliente.llamadas[0]["messages"][0]["content"]
    assert f"<documento>\n{trozos[0]}\n</documento>" in cliente.llamadas[1]["messages"][0]["content"]


# Configuración ------------------------------------------------------------------------------------


def test_configuracion_por_defecto(monkeypatch):
    for variable in ("MODEL_PRECISO", "CREADOR_PREGUNTAS_POR_LLAMADA", "CREADOR_MAX_CARACTERES",
                     "CREADOR_TIMEOUT_S", "CREADOR_ESFUERZO", "CREADOR_MAX_TOKENS"):
        monkeypatch.delenv(variable, raising=False)
    cfg = ConfigCreador(_env_file=None)
    assert cfg.model_preciso == "claude-sonnet-5-5"
    assert cfg.creador_preguntas_por_llamada == 5
    assert cfg.creador_timeout_s <= 50  # Vercel corta la función
    assert cfg.creador_esfuerzo == "low"


def test_configuracion_desde_variables_de_entorno(monkeypatch):
    monkeypatch.setenv("CREADOR_PREGUNTAS_POR_LLAMADA", "3")
    monkeypatch.setenv("CREADOR_MAX_CARACTERES", "12000")
    monkeypatch.setenv("MODEL_PRECISO", "claude-sonnet-5-5")
    cfg = ConfigCreador(_env_file=None)
    assert (cfg.creador_preguntas_por_llamada, cfg.creador_max_caracteres) == (3, 12_000)

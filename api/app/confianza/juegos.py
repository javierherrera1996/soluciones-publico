"""Los cuatro juegos de confianza: forma de cada decisión, pago y explicación. Funciones puras, sin base ni reloj.

Cada persona empieza cada juego con 10 fichas y decide en los dos roles (método de estrategia). Se le paga cada rol
con la decisión anónima de su contraparte, así que sus fichas de un juego son la suma de sus dos papeles:

- **Dictador** `{"da": 0..10}`: como quien da, se queda con lo que no dio; como quien recibe, gana lo que le dio
  su colega.
- **Ultimátum** `{"oferta": 0..10, "minimo_aceptable": 0..10}`: como quien propone, gana 10 − oferta si su colega
  la acepta (oferta ≥ mínimo del colega) y 0 si la rechaza; como quien responde, gana lo que le ofrecen si llega a su
  mínimo y 0 si no.
- **Confianza** `{"envia": 0..10, "devuelve": {"3": 0..3, "6": 0..6, …, "30": 0..30}}`: lo enviado se triplica. Como
  quien envía, gana 10 − enviado + lo que le devuelven; como quien recibe, gana el triple de lo que le enviaron menos
  lo que devuelve según su tabla.
- **Bienes públicos** `{"aporta": 0..10}`: grupos de 4. Si el aporte total llega a 20, el fondo se duplica y se
  reparte igual entre los 4 (media ficha se redondea a favor de cada uno); si no, se pierde. Cada uno se queda con lo
  que no aportó.

Las fichas no son XP: al pagar se registra un bonus pequeño (1 XP por ficha, evento `fichas_confianza`) que no entra
a la liga ni al motor.
"""

import math
import random
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

Juego = Literal["dictador", "ultimatum", "confianza", "bienes_publicos"]
JUEGOS: tuple[Juego, ...] = ("dictador", "ultimatum", "confianza", "bienes_publicos")
Contraparte = Literal["colega", "sintetico", "mixto"]

FICHAS = 10
TRIPLE = 3
TAMANO_GRUPO = 4  # bienes públicos
UMBRAL = 20
MULTIPLICADOR_FONDO = 2
RECIBIDOS = tuple(TRIPLE * n for n in range(1, FICHAS + 1))  # 3, 6, ..., 30: lo que puede llegarle a quien recibe
XP_POR_FICHA = 1

Fichas = Annotated[int, Field(strict=True, ge=0, le=FICHAS)]


class _Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class DecisionDictador(_Decision):
    da: Fichas


class DecisionUltimatum(_Decision):
    oferta: Fichas
    minimo_aceptable: Fichas


class DecisionConfianza(_Decision):
    envia: Fichas
    devuelve: dict[str, Annotated[int, Field(strict=True, ge=0)]]

    @field_validator("devuelve")
    @classmethod
    def _tabla_completa(cls, tabla: dict[str, int]) -> dict[str, int]:
        esperadas = {str(r) for r in RECIBIDOS}
        if set(tabla) != esperadas:
            raise ValueError("devuelve debe traer exactamente los montos 3, 6, 9, …, 30.")
        for recibido, devuelto in tabla.items():
            if devuelto > int(recibido):
                raise ValueError(f"Si recibes {recibido}, puedes devolver como máximo {recibido}.")
        return {str(r): tabla[str(r)] for r in RECIBIDOS}  # en orden


class DecisionBienesPublicos(_Decision):
    aporta: Fichas


MODELOS: dict[str, type[_Decision]] = {
    "dictador": DecisionDictador,
    "ultimatum": DecisionUltimatum,
    "confianza": DecisionConfianza,
    "bienes_publicos": DecisionBienesPublicos,
}

NUMERO_DE_CONTRAPARTES = {"dictador": 1, "ultimatum": 1, "confianza": 1, "bienes_publicos": TAMANO_GRUPO - 1}


class DecisionInvalida(ValueError):
    """La decisión no tiene la forma de su juego. El mensaje es para la persona."""


def validar_decision(juego: str, datos: Any) -> dict[str, Any]:
    """La decisión normalizada (como se guarda en `decisiones_confianza.decision`) o DecisionInvalida."""
    modelo = MODELOS.get(juego)
    if modelo is None:
        raise DecisionInvalida(f"No conocemos el juego {juego!r}.")
    try:
        return modelo.model_validate(datos).model_dump()
    except ValidationError as e:
        primero = e.errors()[0]
        campo = ".".join(str(x) for x in primero.get("loc", ()))
        mensaje = str(primero.get("ctx", {}).get("error") or primero.get("msg", ""))
        raise DecisionInvalida(f"Revisa la decisión ({campo}): {mensaje}" if campo else mensaje) from e


# Pago ---------------------------------------------------------------------------------------------


def _devuelto(tabla: dict[str, int], enviado: int) -> int:
    return tabla[str(TRIPLE * enviado)] if enviado > 0 else 0


def pago_dictador(propia: dict, otra: dict) -> tuple[int, dict]:
    da, recibido = propia["da"], otra["da"]
    detalle = {
        "como_quien_da": {"diste": da, "te_quedaste": FICHAS - da},
        "como_quien_recibe": {"recibiste": recibido},
    }
    return FICHAS - da + recibido, detalle


def pago_ultimatum(propia: dict, otra: dict) -> tuple[int, dict]:
    oferta, minimo = propia["oferta"], propia["minimo_aceptable"]
    aceptada = oferta >= otra["minimo_aceptable"]
    te_ofrecieron = otra["oferta"]
    aceptaste = te_ofrecieron >= minimo
    propone = {"ofreciste": oferta, "aceptada": aceptada, "ganaste": FICHAS - oferta if aceptada else 0}
    responde = {
        "te_ofrecieron": te_ofrecieron,
        "tu_minimo": minimo,
        "aceptaste": aceptaste,
        "ganaste": te_ofrecieron if aceptaste else 0,
    }
    return propone["ganaste"] + responde["ganaste"], {"como_quien_propone": propone, "como_quien_responde": responde}


def pago_confianza(propia: dict, otra: dict) -> tuple[int, dict]:
    enviaste, te_enviaron = propia["envia"], otra["envia"]
    te_devolvieron = _devuelto(otra["devuelve"], enviaste)
    devolviste = _devuelto(propia["devuelve"], te_enviaron)
    envia = {
        "enviaste": enviaste,
        "llego_triplicado": TRIPLE * enviaste,
        "te_devolvieron": te_devolvieron,
        "ganaste": FICHAS - enviaste + te_devolvieron,
    }
    recibe = {
        "te_enviaron": te_enviaron,
        "recibiste_triplicado": TRIPLE * te_enviaron,
        "devolviste": devolviste,
        "ganaste": TRIPLE * te_enviaron - devolviste,
    }
    return envia["ganaste"] + recibe["ganaste"], {"como_quien_envia": envia, "como_quien_recibe": recibe}


def pago_bienes_publicos(propia: dict, otras: list[dict]) -> tuple[int, dict]:
    if len(otras) != TAMANO_GRUPO - 1:
        raise ValueError(f"Bienes públicos se juega en grupos de {TAMANO_GRUPO}.")
    aportaste = propia["aporta"]
    aportes_otros = sorted((o["aporta"] for o in otras), reverse=True)  # sin orden de llegada: anónimo
    total = aportaste + sum(aportes_otros)
    se_logro = total >= UMBRAL
    fondo = MULTIPLICADOR_FONDO * total if se_logro else 0
    a_cada_uno = math.ceil(fondo / TAMANO_GRUPO)  # media ficha, a favor de cada uno
    ganaste = FICHAS - aportaste + a_cada_uno
    detalle = {
        "aportaste": aportaste,
        "aportes_otros": aportes_otros,
        "total": total,
        "umbral": UMBRAL,
        "se_logro": se_logro,
        "fondo": fondo,
        "a_cada_uno": a_cada_uno,
        "te_quedaste": FICHAS - aportaste,
        "ganaste": ganaste,
    }
    return ganaste, detalle


def pagar(juego: str, propia: dict, contrapartes: list[dict]) -> tuple[int, dict]:
    """Fichas ganadas y detalle del juego con las decisiones de las contrapartes (1, o 3 en bienes públicos)."""
    if len(contrapartes) != NUMERO_DE_CONTRAPARTES[juego]:
        raise ValueError(f"{juego} necesita {NUMERO_DE_CONTRAPARTES[juego]} contraparte(s).")
    if juego == "dictador":
        return pago_dictador(propia, contrapartes[0])
    if juego == "ultimatum":
        return pago_ultimatum(propia, contrapartes[0])
    if juego == "confianza":
        return pago_confianza(propia, contrapartes[0])
    return pago_bienes_publicos(propia, contrapartes)


# Explicación corta, en lenguaje claro ------------------------------------------------------------


def _fichas(n: int) -> str:
    return "1 ficha" if n == 1 else f"{n} fichas"


def explicar(juego: str, detalle: dict) -> str:
    """Lo que pasó, en una o dos frases cortas (se muestra tal cual: nunca HTML)."""
    if juego == "dictador":
        da, recibe = detalle["como_quien_da"], detalle["como_quien_recibe"]
        return (
            f"Diste {_fichas(da['diste'])} y te quedaste con {da['te_quedaste']}. "
            f"Tu colega te dio {_fichas(recibe['recibiste'])}."
        )
    if juego == "ultimatum":
        p, r = detalle["como_quien_propone"], detalle["como_quien_responde"]
        propuesta = (
            f"Ofreciste {_fichas(p['ofreciste'])} y tu colega aceptó: ganaste {p['ganaste']}."
            if p["aceptada"]
            else f"Ofreciste {_fichas(p['ofreciste'])} y tu colega no aceptó: nadie ganó en esa parte."
        )
        respuesta = (
            f"Te ofrecieron {r['te_ofrecieron']} y aceptaste."
            if r["aceptaste"]
            else f"Te ofrecieron {r['te_ofrecieron']}, menos de tu mínimo ({r['tu_minimo']}), y no aceptaste."
        )
        return f"{propuesta} {respuesta}"
    if juego == "confianza":
        e, r = detalle["como_quien_envia"], detalle["como_quien_recibe"]
        enviar = (
            f"Enviaste {e['enviaste']}, llegaron {e['llego_triplicado']} y te devolvieron {e['te_devolvieron']}."
            if e["enviaste"]
            else "No enviaste fichas: te quedaste con tus 10."
        )
        recibir = (
            f"Te enviaron {r['te_enviaron']}, recibiste {r['recibiste_triplicado']} y devolviste {r['devolviste']}."
            if r["te_enviaron"]
            else "Tu colega no te envió fichas."
        )
        return f"{enviar} {recibir}"
    if detalle["se_logro"]:
        return (
            f"Entre los 4 aportaron {detalle['total']} y llegaron a la meta de {detalle['umbral']}: el fondo se "
            f"duplicó a {detalle['fondo']} y a cada uno le tocaron {detalle['a_cada_uno']}."
        )
    return (
        f"Entre los 4 aportaron {detalle['total']}, no llegaron a {detalle['umbral']} y el fondo se perdió. "
        f"Te quedaste con las {detalle['te_quedaste']} que no aportaste."
    )


# Jugador sintético de respaldo -------------------------------------------------------------------


def decision_sintetica(juego: str, rng: random.Random) -> dict[str, Any]:
    """Una decisión plausible para un jugador sintético, por si la base no tiene ninguno con quién emparejar.

    Los valores siguen lo típico en la literatura (ofertas entre 30 % y 50 %, se devuelve cerca de un tercio de lo
    recibido, aportes medios en bienes públicos). Solo se usa en la demo: la pantalla dice que es sintético."""
    if juego == "dictador":
        return {"da": rng.choice((0, 1, 2, 3, 3, 4, 5, 5, 5, 6))}
    if juego == "ultimatum":
        return {"oferta": rng.choice((3, 4, 4, 5, 5, 5, 6)), "minimo_aceptable": rng.choice((1, 2, 3, 3, 4, 4, 5))}
    if juego == "confianza":
        proporcion = rng.choice((0.0, 0.2, 1 / 3, 1 / 3, 0.4, 0.5))
        return {
            "envia": rng.choice((0, 2, 3, 5, 5, 5, 6, 8, 10)),
            "devuelve": {str(r): round(r * proporcion) for r in RECIBIDOS},
        }
    if juego == "bienes_publicos":
        return {"aporta": rng.choice((0, 3, 5, 5, 6, 7, 8, 10))}
    raise ValueError(f"No conocemos el juego {juego!r}.")

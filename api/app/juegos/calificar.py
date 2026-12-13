"""Calificación fija, sin IA, de los juegos rápidos y de decidir (SPEC §4 «Dos ejes» y §16).

Funciones puras: reciben el ítem completo (formato `juego_<juego>_contenido`) y lo que respondió la persona, y
devuelven el detalle del resultado y los aciertos por habilidad, que van a `registrar_aciertos`. Si la respuesta no
encaja con el ítem (una opción que no existe, una fila incompleta), lanzan `RespuestaInvalida`.

- **¿Qué le faltó?** Cada opción es un elemento calificado: acierta si la persona la marca cuando falta, o la deja
  sin marcar cuando la respuesta del colega sí la tenía. Cada opción alimenta su habilidad.
- **Termómetro.** Se recorre el árbol desde el inicio con las opciones elegidas hasta un nodo final. El ánimo se mueve
  con el efecto de cada opción y se queda entre 0 y 100. Cada decisión acierta si eligió la opción que más sube el
  ánimo en ese turno (y sube), y alimenta la habilidad de su nodo. Se gana si el ánimo final llega a la meta.
- **La fila.** Primero van las personas con turno prioritario, en cualquier orden entre ellas, y después el turno
  regular por orden de llegada (Manual V3, capítulo II, páginas 9 y 10). Una persona prioritaria acierta si quedó
  dentro de los primeros k puestos (k = cuántas prioritarias hay); una del turno regular, si quedó justo en su puesto.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

ANIMO_MIN, ANIMO_MAX = 0, 100


class RespuestaInvalida(ValueError):
    """La respuesta no corresponde al ítem. La ruta la convierte en VALIDACION."""


@dataclass
class Calificacion:
    detalle: dict[str, Any]
    por_habilidad: dict[str, list[bool]] = field(default_factory=dict)

    @property
    def aciertos(self) -> int:
        return sum(sum(v) for v in self.por_habilidad.values())

    @property
    def total(self) -> int:
        return sum(len(v) for v in self.por_habilidad.values())


def _sumar(por_habilidad: dict[str, list[bool]], habilidad: str, acierto: bool) -> None:
    por_habilidad.setdefault(habilidad, []).append(acierto)


# ¿Qué le faltó? -----------------------------------------------------------------------------------


def calificar_que_le_falto(item: Mapping[str, Any], marcadas: Sequence[str]) -> Calificacion:
    ids = [o["id"] for o in item["opciones"]]
    sobran = [m for m in marcadas if m not in ids]
    if sobran:
        raise RespuestaInvalida(f"Esas opciones no están en el caso: {', '.join(sobran)}.")
    elegidas = set(marcadas)
    por_habilidad: dict[str, list[bool]] = {}
    opciones = []
    for o in item["opciones"]:
        marcada = o["id"] in elegidas
        acierto = marcada == bool(o["falta"])
        _sumar(por_habilidad, o["habilidad"], acierto)
        opciones.append({"id": o["id"], "texto": o["texto"], "falta": bool(o["falta"]), "marcada": marcada,
                         "acierto": acierto, "habilidad": o["habilidad"]})
    detalle = {
        "perfecto": all(o["acierto"] for o in opciones),
        "opciones": opciones,
        "explicacion": item["explicacion"],
        "respuesta_mejorada": item["respuesta_mejorada"],
        "fuentes": list(item["fuentes"]),
    }
    return Calificacion(detalle, por_habilidad)


# Termómetro ---------------------------------------------------------------------------------------


def acotar(animo: int) -> int:
    return max(ANIMO_MIN, min(ANIMO_MAX, animo))


def calificar_termometro(item: Mapping[str, Any], elegidas: Sequence[str]) -> Calificacion:
    nodos = {n["id"]: n for n in item["nodos"]}
    actual = nodos[item["inicio"]]
    animo = acotar(int(item["animo_inicial"]))
    por_habilidad: dict[str, list[bool]] = {}
    recorrido = []
    for paso, opcion_id in enumerate(elegidas, 1):
        if actual["fin"]:
            raise RespuestaInvalida("La conversación ya había terminado: sobran decisiones.")
        opciones = actual["opciones"]
        elegida = next((o for o in opciones if o["id"] == opcion_id), None)
        if elegida is None:
            raise RespuestaInvalida(f"En el turno {paso} no existe la opción «{opcion_id}».")
        mejor = max(opciones, key=lambda o: o["efecto"])
        acierto = elegida["efecto"] == mejor["efecto"] and elegida["efecto"] > 0
        animo = acotar(animo + int(elegida["efecto"]))
        habilidad = actual.get("habilidad") or item["habilidades"][0]
        _sumar(por_habilidad, habilidad, acierto)
        recorrido.append({
            "nodo": actual["id"],
            "ciudadano": actual["ciudadano"],
            "elegida": {"id": elegida["id"], "texto": elegida["texto"], "efecto": int(elegida["efecto"])},
            "animo": animo,
            "acierto": acierto,
            "habilidad": habilidad,
            "retro": elegida["retro"],
            "fuente": elegida["fuente"],
            "mejor": None if acierto else {"texto": mejor["texto"], "retro": mejor["retro"]},
        })
        siguiente = nodos.get(elegida["va_a"])
        if siguiente is None:  # el contenido se revisa al cargarlo; esto no debería pasar
            raise RespuestaInvalida("El caso tiene un camino roto.")
        actual = siguiente
    if not actual["fin"]:
        raise RespuestaInvalida("Faltan decisiones: la conversación no llegó a un final.")
    detalle = {
        "animo_inicial": acotar(int(item["animo_inicial"])),
        "animo_final": animo,
        "meta": int(item["meta"]),
        "gano": animo >= int(item["meta"]),
        "final": actual["ciudadano"],
        "recorrido": recorrido,
    }
    return Calificacion(detalle, por_habilidad)


# La fila ------------------------------------------------------------------------------------------


def orden_correcto(item: Mapping[str, Any]) -> list[str]:
    """Prioritarias por orden de llegada y después el turno regular por orden de llegada."""
    personas = sorted(item["personas"], key=lambda p: p["llegada"])
    return [p["id"] for p in personas if p["prioritaria"]] + [p["id"] for p in personas if not p["prioritaria"]]


def calificar_la_fila(item: Mapping[str, Any], orden: Sequence[str]) -> Calificacion:
    por_id = {p["id"]: p for p in item["personas"]}
    if sorted(orden) != sorted(por_id) or len(set(orden)) != len(orden):
        raise RespuestaInvalida("Ordena a todas las personas de la fila, cada una una sola vez.")
    correcto = orden_correcto(item)
    k = sum(1 for p in item["personas"] if p["prioritaria"])
    por_habilidad: dict[str, list[bool]] = {}
    personas = []
    for posicion, pid in enumerate(orden, 1):
        p = por_id[pid]
        acierto = posicion <= k if p["prioritaria"] else correcto.index(pid) + 1 == posicion
        _sumar(por_habilidad, p["habilidad"], acierto)
        personas.append({
            "id": pid, "emoji": p["emoji"], "descripcion": p["descripcion"], "dice": p.get("dice"),
            "llegada": p["llegada"], "prioritaria": bool(p["prioritaria"]), "posicion": posicion,
            "acierto": acierto, "motivo": p["motivo"], "fuente": p["fuente"], "habilidad": p["habilidad"],
        })
    detalle = {
        "orden_correcto": correcto,
        "personas": personas,
        "regla": item["regla"],
        "fuentes": list(item["fuentes"]),
    }
    return Calificacion(detalle, por_habilidad)


CALIFICADORES = {
    "que_le_falto": lambda item, entrada: calificar_que_le_falto(item, entrada["marcadas"]),
    "termometro": lambda item, entrada: calificar_termometro(item, entrada["elegidas"]),
    "la_fila": lambda item, entrada: calificar_la_fila(item, entrada["orden"]),
}


# Lo que ve el usuario antes de responder ---------------------------------------------------------


def vista_publica(juego: str, item: Mapping[str, Any]) -> dict[str, Any]:
    """El ítem sin lo que revela la respuesta (formato `juego_<juego>`)."""
    base = {"juego": juego, "id": item["id"], "titulo": item["titulo"], "habilidades": list(item["habilidades"])}
    if juego == "que_le_falto":
        return base | {
            "canal": item["canal"], "enunciado": item["enunciado"], "respuesta_colega": item["respuesta_colega"],
            "opciones": [{"id": o["id"], "texto": o["texto"]} for o in item["opciones"]], "ficticio": True,
        }
    if juego == "termometro":
        return base | {
            "canal": item["canal"], "perfil": dict(item["perfil"]), "animo_inicial": item["animo_inicial"],
            "meta": item["meta"], "inicio": item["inicio"],
            "nodos": [
                {"id": n["id"], "ciudadano": n["ciudadano"], "fin": n["fin"],
                 "opciones": [{"id": o["id"], "texto": o["texto"], "efecto": o["efecto"], "va_a": o["va_a"]}
                              for o in n["opciones"]]}
                for n in item["nodos"]
            ],
            "ficticio": True,
        }
    if juego == "la_fila":
        personas = sorted(item["personas"], key=lambda p: p["llegada"])
        return base | {
            "contexto": item["contexto"],
            "personas": [{"id": p["id"], "emoji": p["emoji"], "descripcion": p["descripcion"], "dice": p.get("dice"),
                          "llegada": p["llegada"]} for p in personas],
            "ficticio": True,
        }
    raise KeyError(juego)

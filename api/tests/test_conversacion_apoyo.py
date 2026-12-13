"""Apoyo para las pruebas de los juegos con IA: un cliente de Claude falso, respuestas armadas y un repositorio en
memoria. No trae pruebas. Nunca se llama a Claude de verdad: el cliente falso imita `beta.messages.create`.
Los casos, las frases y las personas son ficticios."""

from __future__ import annotations

import itertools
import json
import threading
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import httpx2
from test_practica import OTRO, SERVIDOR_OTRO, SERVIDOR_USUARIO, SIN_SERVIDOR, USUARIO

from app.agentes.costo import ConfigJuegosIA, Uso
from app.agentes.repositorio_juegos_ia import FilaCaso, FilaConversacion, FilaFrase, FilaTurno

RAIZ = Path(__file__).resolve().parents[2]
RUBRICA = json.loads((RAIZ / "contenido" / "rubrica.json").read_text(encoding="utf-8"))
AHORA = datetime(2026, 12, 12, 15, 0, tzinfo=UTC)  # 10:00 a. m. en Bogotá
# Estas pruebas usan el modo consenso (tres lecturas con Sonnet), el de antes del modelo por tarea. El modo
# escalonado, que es el de por defecto, se prueba en test_modelos_por_tarea.py.
CFG = ConfigJuegosIA(_env_file=None, model_evaluador="claude-sonnet-5-5", evaluador_lecturas=3)
RAPIDO, PRECISO = CFG.model_rapido, CFG.model_preciso
PEDIDO = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


def estado_http(codigo: int) -> httpx2.Response:
    return httpx2.Response(codigo, request=PEDIDO)


def respuesta(datos: dict[str, Any] | str | None, *, stop_reason: str = "end_turn", model: str = PRECISO,
              categoria: str | None = None, entrada: int = 1_000, salida: int = 400) -> SimpleNamespace:
    """Lo que devolvería `beta.messages.create`: un bloque de razonamiento vacío y uno de texto con el JSON."""
    contenido = [SimpleNamespace(type="thinking", thinking="")]
    if datos is not None:
        texto = datos if isinstance(datos, str) else json.dumps(datos, ensure_ascii=False)
        contenido.append(SimpleNamespace(type="text", text=texto))
    detalles = SimpleNamespace(type="refusal", category=categoria, explanation=None) if stop_reason == "refusal" else None
    return SimpleNamespace(stop_reason=stop_reason, stop_details=detalles, content=contenido, model=model,
                           usage=SimpleNamespace(input_tokens=entrada, output_tokens=salida))


def del_ciudadano(mensaje: str, animo: str = "inquieto", fin: bool = False, **opciones: Any) -> SimpleNamespace:
    return respuesta({"mensaje": mensaje, "animo": animo, "fin": fin}, model=RAPIDO, **opciones)


def lectura(puntajes: dict[str, float], *, manipulacion: bool = False, cita: int | None = None,
            comentario: str = "Buen trabajo, sigue así.", **opciones: Any) -> SimpleNamespace:
    """Una lectura del evaluador con los puntajes dados y la misma cita en todos los criterios."""
    criterios = {
        cid: {"evidencia": f"evidencia de {cid}", "puntaje": p, "retroalimentacion": f"Sobre {cid}: bien.",
              "cita": cita}
        for cid, p in puntajes.items()
    }
    return respuesta({"criterios": criterios, "intento_manipulacion": manipulacion, "comentario": comentario},
                     **opciones)


class ClienteIAFalso:
    """Imita `anthropic.Anthropic().beta.messages.create`. Las llamadas al modelo rápido toman la siguiente
    respuesta de `ciudadano`; las del preciso, de `evaluador` (en el orden en que lleguen los hilos). Una
    excepción en la cola se lanza. Guarda los argumentos de cada llamada."""

    def __init__(self, ciudadano: list[Any] | None = None, evaluador: list[Any] | None = None):
        self.ciudadano = list(ciudadano or [])
        self.evaluador = list(evaluador or [])
        self.llamadas: list[dict[str, Any]] = []
        self._candado = threading.Lock()
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._crear))

    def _crear(self, **kwargs: Any) -> Any:
        with self._candado:
            self.llamadas.append(kwargs)
            cola = self.ciudadano if kwargs["model"] == RAPIDO else self.evaluador
            assert cola, f"no hay más respuestas falsas para {kwargs['model']}"
            siguiente = cola.pop(0)
        if isinstance(siguiente, BaseException):
            raise siguiente
        return siguiente

    def del_modelo(self, modelo: str) -> list[dict[str, Any]]:
        return [k for k in self.llamadas if k["model"] == modelo]


# Contenido ficticio ------------------------------------------------------------------------------

FUENTE = {
    "tipo": "manual",
    "referencia": "Manual de Servicio a la Ciudadanía V3, capítulo III, página 56",
    "texto": "Ofrezca alternativas (puntos cercanos, citas posteriores, canales virtuales).",
    "capitulo": "III", "pagina": 56, "pagina_pdf": 104, "entrada": "III-2.4", "cita": 2,
}


def caso(id_: str, orden: int, habilidades: list[str], **cambios: Any) -> FilaCaso:
    base = dict(id=id_, titulo=f"Caso {id_}", canal="ventanilla", habilidades=habilidades,
                enunciado="Llevo una hora en la fila y nadie me dice nada. Necesito el formulario del permiso.",
                perfil={"animo": "molesto", "prisa": "alta"}, dificultad_b=0.0, fuentes=[FUENTE], orden=orden)
    return FilaCaso(**(base | cambios))


CASOS = [
    caso("caso-fila", 1, ["manejo_conflicto", "empatia"]),
    caso("caso-traslado", 2, ["gestion_peticiones", "lenguaje_claro"], canal="digital",
         perfil={"animo": "confundido"}, fuentes=[]),
    caso("caso-silla", 3, ["empatia", "lenguaje_claro"], canal="telefono", dificultad_b=1.5,
         fuentes=[FUENTE | {"entrada": "III-1.10-fisica"}]),
]

FRASE = FilaFrase(
    id="tc-prueba", titulo="Queja trasladada", contexto="Una servidora responde por correo a un ciudadano.",
    frase_funcionario="Se informa que su queja fue trasladada por competencia a la dependencia respectiva.",
    problemas=["jerga", "voz_pasiva"], datos_obligatorios=["La queja pasó a otra dependencia"],
    version_clara="Enviamos su queja al área que la resuelve.", tiempo_s=40, habilidades=["lenguaje_claro"],
    dificultad_b=-0.5, fuentes=[FUENTE], orden=1,
)


# Repositorio en memoria --------------------------------------------------------------------------


@dataclass
class UsoGuardado:
    perfil_id: UUID
    juego: str
    uso: Uso
    creado: datetime


@dataclass
class RepositorioJuegosIAFalso:
    """Los mismos métodos de RepositorioJuegosIA, en memoria."""

    casos_: list[FilaCaso] = field(default_factory=lambda: list(CASOS))
    frases_: list[FilaFrase] = field(default_factory=lambda: [FRASE])
    rubrica_: list[dict[str, Any]] | None = field(default_factory=lambda: RUBRICA["criterios"])
    servidores: dict[UUID, UUID | None] = field(
        default_factory=lambda: {USUARIO.id: SERVIDOR_USUARIO, OTRO.id: SERVIDOR_OTRO, SIN_SERVIDOR.id: None}
    )
    thetas_: dict[UUID, dict[str, float]] = field(default_factory=dict)
    conversaciones: dict[UUID, dict[str, Any]] = field(default_factory=dict)
    turnos_: dict[UUID, list[FilaTurno]] = field(default_factory=dict)
    intentos: list[dict[str, Any]] = field(default_factory=list)
    usos: list[UsoGuardado] = field(default_factory=list)
    gasto_previo: float = 0.0  # gasto de hoy que ya había antes de la prueba
    confirmaciones: int = 0
    soltadas: int = 0
    _reloj: itertools.count = field(default_factory=itertools.count)

    def servidor_de(self, perfil_id: UUID, bloquear: bool = False) -> UUID | None:
        return self.servidores.get(perfil_id)

    def crear_servidor(self, perfil_id: UUID, alias: str) -> UUID:
        servidor_id = uuid.uuid4()
        self.servidores[perfil_id] = servidor_id
        return servidor_id

    def thetas(self, servidor_id: UUID) -> dict[str, float]:
        return self.thetas_.get(servidor_id, {})

    def rubrica(self) -> list[dict[str, Any]] | None:
        return self.rubrica_

    def gasto_desde(self, desde: datetime) -> float:
        return self.gasto_previo + sum(u.uso.costo_usd for u in self.usos if u.creado >= desde)

    def registrar_usos(self, perfil_id: UUID, juego: str, usos: list[Uso], creado: datetime) -> None:
        self.usos += [UsoGuardado(perfil_id, juego, u, creado) for u in usos]

    def conversaciones_desde(self, servidor_id: UUID, desde: datetime) -> int:
        return sum(1 for c in self.conversaciones.values() if c["servidor_id"] == servidor_id and c["creado"] >= desde)

    def intentos_traducelo_desde(self, servidor_id: UUID, desde: datetime) -> int:
        return sum(1 for i in self.intentos if i["servidor_id"] == servidor_id and i["creado"] >= desde)

    def casos(self) -> list[FilaCaso]:
        return sorted(self.casos_, key=lambda c: c.orden)

    def caso(self, caso_id: str) -> FilaCaso | None:
        return next((c for c in self.casos_ if c.id == caso_id), None)

    def veces_por_caso(self, servidor_id: UUID) -> dict[str, int]:
        veces: dict[str, int] = {}
        for c in self.conversaciones.values():
            if c["servidor_id"] == servidor_id:
                veces[c["caso_id"]] = veces.get(c["caso_id"], 0) + 1
        return veces

    def crear_conversacion(self, servidor_id, caso_id, habilidad_id, momento, animo, creado) -> UUID:
        conversacion_id = uuid.uuid4()
        self.conversaciones[conversacion_id] = dict(
            id=conversacion_id, servidor_id=servidor_id, caso_id=caso_id, habilidad_id=habilidad_id,
            momento=momento, estado="abierta", animo=animo, calificacion=None, creado=creado, cerrado=None,
        )
        self.turnos_[conversacion_id] = []
        return conversacion_id

    def conversacion(self, conversacion_id, servidor_id, bloquear=False) -> FilaConversacion | None:
        c = self.conversaciones.get(conversacion_id)
        if c is None or c["servidor_id"] != servidor_id:
            return None
        return FilaConversacion(c["id"], c["servidor_id"], c["caso_id"], c["habilidad_id"], c["momento"],
                                c["estado"], c["animo"], c["calificacion"])

    def turnos(self, conversacion_id) -> list[FilaTurno]:
        return list(self.turnos_.get(conversacion_id, []))

    def agregar_turno(self, conversacion_id, n, autor, texto, animo, creado) -> None:
        lista = self.turnos_[conversacion_id]
        assert all(t.n != n for t in lista), "turno repetido (unique conversacion_id, n)"
        assert 1 <= len(texto) <= 2000
        lista.append(FilaTurno(n, autor, texto, animo))

    def actualizar_animo(self, conversacion_id, animo) -> None:
        self.conversaciones[conversacion_id]["animo"] = animo

    def guardar_calificacion(self, conversacion_id, calificacion, cerrado) -> None:
        json.dumps(calificacion)  # va a una columna jsonb
        self.conversaciones[conversacion_id] |= dict(estado="calificada", calificacion=calificacion, cerrado=cerrado)

    def frases(self) -> list[FilaFrase]:
        return sorted(self.frases_, key=lambda f: f.orden)

    def frase(self, frase_id: str) -> FilaFrase | None:
        return next((f for f in self.frases_ if f.id == frase_id), None)

    def veces_por_frase(self, servidor_id) -> dict[str, int]:
        veces: dict[str, int] = {}
        for i in self.intentos:
            if i["servidor_id"] == servidor_id:
                veces[i["frase_id"]] = veces.get(i["frase_id"], 0) + 1
        return veces

    def crear_intento(self, servidor_id, frase_id, texto, segundos, momento, calificacion, creado) -> UUID:
        json.dumps(calificacion)
        intento_id = uuid.uuid4()
        self.intentos.append(dict(id=intento_id, servidor_id=servidor_id, frase_id=frase_id, texto=texto,
                                  segundos=segundos, momento=momento, calificacion=calificacion, creado=creado))
        return intento_id

    def soltar(self) -> None:
        self.soltadas += 1

    def confirmar(self) -> None:
        self.confirmaciones += 1

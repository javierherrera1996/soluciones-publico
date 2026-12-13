"""El motor con la base: qué pregunta sigue, qué pasa al responder y qué pasa al autoevaluarse (SPEC §7 y §8).

Las rutas llaman estas funciones con un `RepositorioMotor`; ninguna confirma la transacción.
"""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import Depends

from app.errores import ErrorApi
from app.esquemas import Perfil
from app.motor.bkt import P_L0, actualizar_bkt, dominada, es_acierto, nivel, para_guardar
from app.motor.config import ConfigMotor
from app.motor.dimensiones import NOMBRES, ORDEN_DIMENSIONES, avances, de_mas_debil_a_mas_fuerte, orden_habilidad
from app.motor.elo import actualizar_elo
from app.motor.esquemas import (
    DimensionDominio,
    Dominio,
    DominioDimensiones,
    HabilidadDeDimension,
    HabilidadDominio,
)
from app.motor.repositorio import FilaPregunta, RepositorioMotor, repositorio_motor
from app.motor.selector import DIAS_SIN_REPETIR, EstadoHabilidad, Historial, elegir, repaso_pendiente

EVENTO_RESPUESTA = "respuesta_pregunta"


def ahora_utc() -> datetime:
    """Dependencia: el instante actual. En pruebas se reemplaza para fijar el reloj."""
    return datetime.now(UTC)


def tras_observar(estado: EstadoHabilidad, aciertos: list[bool], ahora: datetime) -> EstadoHabilidad:
    """El estado después de varios intentos seguidos (uno por pregunta o por criterio): BKT en orden, un intento
    por cada uno y `dominada_en` la primera vez que llega a 0,95. `dominada_en` no se borra si después baja:
    los repasos siguen contando desde la primera vez."""
    p = estado.p_dominio
    for acierto in aciertos:
        p = actualizar_bkt(p, acierto)
    p = para_guardar(p)
    dominada_en = estado.dominada_en or (ahora if dominada(p) else None)
    return EstadoHabilidad(p, estado.theta, estado.intentos + len(aciertos), dominada_en)


# GET /v1/preguntas/siguiente ---------------------------------------------------------------------


def siguiente_pregunta(
    repo: RepositorioMotor, perfil: Perfil, ahora: datetime, cfg: ConfigMotor, habilidad: str | None = None
) -> FilaPregunta:
    """La pregunta aprobada que toca según el selector. Si no hay aprobadas, o ninguna cumple las reglas (todo
    respondido en la semana, o solo quedan habilidades nuevas y hoy ya empezó las del día), NO_ENCONTRADO.

    El desafío va a la dimensión más débil y, en ella, a la habilidad más débil (§8.5). `habilidad` es la que pide
    la sesión diaria (`?habilidad=`): va primero si tiene preguntas disponibles, después de un repaso vencido.

    La cuenta demo no tiene tope de habilidades nuevas y, si ya no quedan preguntas, repite la que respondió hace
    más tiempo: en la demo el jurado no se puede quedar en «Vuelve mañana»."""
    candidatas = repo.candidatas()
    if not candidatas:
        raise ErrorApi("NO_ENCONTRADO", "Todavía no hay preguntas para practicar.")
    servidor_id = repo.servidor_de(perfil.id)
    estados = repo.estados(servidor_id) if servidor_id else {}
    historial = Historial.desde(repo.historial(servidor_id) if servidor_id else [])
    eleccion = elegir(
        candidatas, estados, historial, ahora, cfg.dias,
        nuevas_por_dia=None if perfil.es_demo else cfg.habilidades_nuevas_por_dia,
        repetir_si_no_hay=perfil.es_demo,
        dimension_de=repo.dimensiones(),
        preferida=habilidad,
    )
    fila = repo.pregunta(eleccion.pregunta_id) if eleccion else None
    if fila is None:
        raise ErrorApi("NO_ENCONTRADO", "Por hoy no hay más preguntas para ti. Vuelve mañana.")
    return fila


# POST /v1/preguntas/{id}/respuesta ---------------------------------------------------------------


def registrar_respuesta(
    repo: RepositorioMotor,
    perfil: Perfil,
    pregunta: FilaPregunta,
    elegida: int,
    ahora: datetime,
    cfg: ConfigMotor,
) -> bool:
    """Guarda la respuesta, mueve el motor y deja el evento. Devuelve si acertó.

    - Con habilidad: BKT y Elo de la persona en `dominio`, y Elo de la pregunta en `dificultad_b`.
    - Sin habilidad (`habilidad_id` null): solo la respuesta y el evento.
    - Si la persona ya respondió esta pregunta en los últimos 7 días (un reintento del front o una pregunta que
      el selector no le dio), no guarda ni mueve nada: cada pregunta cuenta una vez por semana. En la cuenta demo
      cada respuesta cuenta, porque el selector le repite preguntas cuando se le acaban.

    El evento `respuesta_pregunta` lleva `repaso_dias` cuando la respuesta fue un repaso vencido: con el de 90
    días se calcula la «Recordación a 3 meses»."""
    correcta = elegida == pregunta.correcta
    servidor_id = repo.servidor_de(perfil.id, bloquear=True)
    if servidor_id is None:  # un usuario sin servidor (p. ej. un admin que pasó a usuario), como en la práctica
        servidor_id = repo.crear_servidor(perfil.id, next(iter((perfil.nombre or "").split()), "Servidor"))
    historial = Historial.desde(repo.historial(servidor_id))
    if not perfil.es_demo and historial.vista_hace_poco(pregunta.id, ahora, DIAS_SIN_REPETIR):
        return correcta

    datos: dict[str, Any] = {
        "pregunta_id": pregunta.id,
        "habilidad_id": pregunta.habilidad_id,
        "curso": pregunta.curso,
        "correcta": correcta,
        "repaso_dias": None,
        "p_dominio_antes": None,
        "p_dominio_despues": None,
    }
    h = pregunta.habilidad_id
    if h is not None:
        antes = repo.estado_para_actualizar(servidor_id, h)
        repaso = repaso_pendiente(antes.dominada_en, historial.ultima_por_habilidad.get(h), ahora, cfg.dias)
        theta, dificultad_b = actualizar_elo(antes.theta, pregunta.dificultad_b, correcta)
        despues = tras_observar(antes, [correcta], ahora)
        despues = EstadoHabilidad(despues.p_dominio, theta, despues.intentos, despues.dominada_en)
        repo.guardar_estado(servidor_id, h, despues, ahora)
        repo.guardar_dificultad(pregunta.id, dificultad_b)
        datos |= {"repaso_dias": repaso, "p_dominio_antes": antes.p_dominio, "p_dominio_despues": despues.p_dominio}

    respuesta_id = repo.crear_respuesta(servidor_id, pregunta.id, elegida, correcta, ahora)
    repo.registrar_evento(perfil.id, EVENTO_RESPUESTA, {"respuesta_id": str(respuesta_id)} | datos, ahora)
    return correcta


# GET /v1/dominio --------------------------------------------------------------------------------


def dominio_de(repo: RepositorioMotor, perfil_id: UUID) -> Dominio:
    """Todas las habilidades con su P(L) y su nivel; sin fila en `dominio`, P(L0) = 0,30."""
    servidor_id = repo.servidor_de(perfil_id)
    estados = repo.estados(servidor_id) if servidor_id else {}
    filas = []
    for id_, nombre in repo.habilidades():
        p = estados[id_].p_dominio if id_ in estados else P_L0
        filas.append(HabilidadDominio(id=id_, nombre=nombre, p_dominio=p, nivel=nivel(p)))
    return Dominio(habilidades=filas)


# GET /v1/yo/dominio ----------------------------------------------------------------------------


def dominio_por_dimension(repo: RepositorioMotor, perfil_id: UUID) -> DominioDimensiones:
    """Las tres dimensiones, en orden (técnicas, socioemocionales, estratégicas), con su avance (promedio de P(L) de
    sus habilidades, §8.5) y sus habilidades de la más débil a la más fuerte. Sin intentos, P(L0) = 0,30."""
    servidor_id = repo.servidor_de(perfil_id)
    estados = repo.estados(servidor_id) if servidor_id else {}
    nombres = dict(repo.habilidades())
    dimension_de = {h: d for h, d in repo.dimensiones().items() if d in ORDEN_DIMENSIONES}
    p_de = {h: e.p_dominio for h, e in estados.items()}
    avance = avances(dimension_de, p_de)
    for d in ORDEN_DIMENSIONES:  # una dimensión sin habilidades sale vacía, con P(L0)
        avance.setdefault(d, P_L0)
    dimensiones = []
    for d in ORDEN_DIMENSIONES:
        suyas = sorted((h for h, dh in dimension_de.items() if dh == d), key=lambda h: (p_de.get(h, P_L0), *orden_habilidad(h)))
        habilidades = [
            HabilidadDeDimension(
                id=h,
                nombre=nombres.get(h, h),
                p_dominio=p_de.get(h, P_L0),
                nivel=nivel(p_de.get(h, P_L0)),
                intentos=estados[h].intentos if h in estados else 0,
            )
            for h in suyas
        ]
        dimensiones.append(
            DimensionDominio(id=d, nombre=NOMBRES[d], avance=avance[d], nivel=nivel(avance[d]), habilidades=habilidades)
        )
    return DominioDimensiones(dimensiones=dimensiones, mas_debil=de_mas_debil_a_mas_fuerte(avance)[0])


# Autoevaluación de la práctica (sprint 1) ---------------------------------------------------------


def registrar_autoevaluacion(
    repo: RepositorioMotor, servidor_id: UUID, respuesta_id: UUID, valores: dict[str, float], ahora: datetime
) -> None:
    """La autoevaluación de un caso alimenta el BKT (SPEC §7): por cada habilidad del caso, cada criterio de esa
    habilidad (`habilidades.criterios`) que la persona calificó es un intento, y 0,7 o más es acierto. Solo mueve
    P(L): la autoevaluación no tiene dificultad de pregunta, así que el Elo no cambia."""
    habilidades = sorted(set(repo.habilidades_de_respuesta(respuesta_id)))
    criterios = repo.criterios(habilidades) if habilidades else {}
    for h in habilidades:  # en orden de id, para bloquear las filas siempre en el mismo orden
        aciertos = [es_acierto(valores[c]) for c in criterios.get(h, []) if c in valores]
        if aciertos:
            despues = tras_observar(repo.estado_para_actualizar(servidor_id, h), aciertos, ahora)
            repo.guardar_estado(servidor_id, h, despues, ahora)


# Juegos y casos (sprint 4 en adelante) ------------------------------------------------------------


def registrar_aciertos(
    repo: RepositorioMotor, servidor_id: UUID, aciertos_por_habilidad: dict[str, list[bool]], ahora: datetime
) -> dict[str, tuple[float, float]]:
    """La entrada común para todo lo que no es una pregunta cerrada: ¿Qué le faltó?, Termómetro, La fila, la
    conversación con el ciudadano simulado y Tradúcelo claro. Cada juego traduce su resultado a aciertos o fallos
    por habilidad (un criterio de la rúbrica con 0,7 o más es un acierto) y llama aquí.

    Solo mueve P(L) (BKT): un juego no tiene la dificultad de una pregunta, así que el Elo no cambia. Devuelve, por
    habilidad, P(L) antes y después. Las habilidades sin aciertos ni fallos se ignoran. Quien llama confirma la
    sesión (`repo.confirmar()`) junto con lo suyo."""
    cambios: dict[str, tuple[float, float]] = {}
    for h in sorted(aciertos_por_habilidad):  # en orden de id, para bloquear las filas siempre en el mismo orden
        aciertos = aciertos_por_habilidad[h]
        if not aciertos:
            continue
        antes = repo.estado_para_actualizar(servidor_id, h)
        despues = tras_observar(antes, aciertos, ahora)
        repo.guardar_estado(servidor_id, h, despues, ahora)
        cambios[h] = (antes.p_dominio, despues.p_dominio)
    return cambios


class MotorPractica:
    """Lo que la práctica del sprint 1 le pide al motor. Se inyecta en la ruta de autoevaluación."""

    def __init__(self, repo: RepositorioMotor, ahora: datetime):
        self.repo, self.ahora = repo, ahora

    def autoevaluacion(self, servidor_id: UUID, respuesta_id: UUID, valores: dict[str, float]) -> None:
        registrar_autoevaluacion(self.repo, servidor_id, respuesta_id, valores, self.ahora)


def motor_practica(
    repo: RepositorioMotor = Depends(repositorio_motor), ahora: datetime = Depends(ahora_utc)
) -> MotorPractica:
    """Dependencia de FastAPI. Usa la misma sesión que la práctica: lo confirma `repo.confirmar()` de la ruta."""
    return MotorPractica(repo, ahora)


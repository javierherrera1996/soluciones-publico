"""Conversación con el ciudadano simulado (HAC-47, HAC-48, HAC-52 y la parte de conversación de HAC-42).

- `POST /v1/conversaciones?habilidad=&momento=`: elige un caso y devuelve el primer mensaje del ciudadano.
- `POST /v1/conversaciones/{id}/turnos`: la persona escribe; el ciudadano (Claude) responde y cambia de ánimo.
- `POST /v1/conversaciones/{id}/calificar`: el evaluador califica con la rúbrica (tres lecturas y la mediana),
  mueve el motor y deja el evento `juego_completado`. Si ya estaba calificada, devuelve la misma calificación.

Solo para el rol usuario. Cada persona ve solo sus conversaciones: su servidor sale de su perfil.
Sin ANTHROPIC_API_KEY o con el gasto del día agotado, NO_DISPONIBLE; con el tope de la persona, LIMITE.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.agentes import ciudadano, evaluador
from app.agentes.costo import ConfigJuegosIA, config_juegos_ia, inicio_del_dia, tope_conversaciones
from app.agentes.esquemas_juegos_ia import (
    Animo,
    CasoConversacion,
    ConversacionInicio,
    ConversacionRespuesta,
    ConversacionResultado,
    Momento,
    NuevoTurno,
    TurnoSalida,
)
from app.agentes.llamada_ia import ErrorIA
from app.agentes.repositorio_juegos_ia import FilaCaso, FilaTurno, RepositorioJuegosIA, repositorio_juegos_ia
from app.agentes.servicio_juegos_ia import (
    cerrar_juego,
    cliente_juegos_ia,
    elegir_caso,
    error_de_ia,
    exigir_cliente,
    exigir_cupo,
    servidor_de,
    texto_limpio,
    validar_habilidad,
)
from app.auth import requiere_rol
from app.errores import ErrorApi
from app.esquemas import Perfil
from app.motor.repositorio import RepositorioMotor, repositorio_motor
from app.motor.servicio import ahora_utc

router = APIRouter(prefix="/v1/conversaciones", tags=["juegos con IA"])
solo_usuario = requiere_rol("usuario")
JUEGO = "conversacion"


def _animo(valor: int) -> Animo:
    return Animo(valor=valor, nivel=ciudadano.nivel_de(valor))


def _turno(t: FilaTurno) -> TurnoSalida:
    return TurnoSalida(n=t.n, autor=t.autor, texto=t.texto, animo=_animo(t.animo) if t.animo is not None else None)


def _caso_salida(caso: FilaCaso) -> CasoConversacion:
    return CasoConversacion(id=caso.id, titulo=caso.titulo, canal=caso.canal, habilidades=caso.habilidades)


def _caso_ciudadano(caso: FilaCaso) -> ciudadano.CasoCiudadano:
    return ciudadano.CasoCiudadano(caso.titulo, caso.canal, caso.enunciado, caso.perfil)


def _restantes(turnos: list[FilaTurno]) -> int:
    return max(0, ciudadano.MAX_TURNOS - sum(1 for t in turnos if t.autor == "servidor"))


def _conversacion_de(repo: RepositorioJuegosIA, perfil: Perfil, conversacion_id: UUID, bloquear: bool = False):
    servidor_id = repo.servidor_de(perfil.id)
    conv = repo.conversacion(conversacion_id, servidor_id, bloquear) if servidor_id else None
    if conv is None:
        raise ErrorApi("NO_ENCONTRADO", "No encontramos esa conversación.")
    return servidor_id, conv


@router.post("", response_model=ConversacionInicio, status_code=status.HTTP_201_CREATED)
def iniciar(
    habilidad: str | None = None,
    momento: Momento | None = None,
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioJuegosIA = Depends(repositorio_juegos_ia),
    cliente: Any = Depends(cliente_juegos_ia),
    cfg: ConfigJuegosIA = Depends(config_juegos_ia),
    ahora: datetime = Depends(ahora_utc),
) -> ConversacionInicio:
    """Elige un caso (de la habilidad pedida, si hay) y abre la conversación con el primer mensaje del ciudadano,
    que es el enunciado del caso: abrir no llama a la IA."""
    validar_habilidad(habilidad)
    exigir_cliente(cliente)
    exigir_cupo(repo, cfg, ahora)
    servidor_id = servidor_de(repo, perfil)
    tope = tope_conversaciones(cfg, perfil.es_demo)
    if repo.conversaciones_desde(servidor_id, inicio_del_dia(ahora)) >= tope:
        raise ErrorApi(
            "LIMITE",
            f"Hoy ya tuviste {tope} conversaciones con el ciudadano, el máximo del día. "
            "Vuelve mañana o sigue con los otros juegos.",
        )
    casos = repo.casos()
    if not casos:
        raise ErrorApi("NO_ENCONTRADO", "Todavía no hay casos para conversar.")
    caso = elegir_caso(casos, habilidad, repo.veces_por_caso(servidor_id), repo.thetas(servidor_id))
    valor = ciudadano.VALOR_ANIMO[ciudadano.animo_inicial(caso.perfil)]
    conversacion_id = repo.crear_conversacion(servidor_id, caso.id, habilidad, momento, valor, ahora)
    repo.agregar_turno(conversacion_id, 0, "ciudadano", caso.enunciado, valor, ahora)
    repo.confirmar()
    return ConversacionInicio(
        id=conversacion_id,
        caso=_caso_salida(caso),
        momento=momento,
        turnos=[_turno(FilaTurno(0, "ciudadano", caso.enunciado, valor))],
        animo=_animo(valor),
        max_turnos=ciudadano.MAX_TURNOS,
        turnos_restantes=ciudadano.MAX_TURNOS,
        estado="abierta",
    )


@router.post("/{conversacion_id}/turnos", response_model=ConversacionRespuesta)
def turno(
    conversacion_id: UUID,
    entrada: NuevoTurno,
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioJuegosIA = Depends(repositorio_juegos_ia),
    cliente: Any = Depends(cliente_juegos_ia),
    cfg: ConfigJuegosIA = Depends(config_juegos_ia),
    ahora: datetime = Depends(ahora_utc),
) -> ConversacionRespuesta:
    """La persona escribe y el ciudadano responde. Hasta 6 turnos; después, solo queda calificar."""
    exigir_cliente(cliente)
    texto = texto_limpio(entrada.texto)
    servidor_id, conv = _conversacion_de(repo, perfil, conversacion_id)
    if conv.estado != "abierta":
        raise ErrorApi("SESION_CERRADA", "Esta conversación ya terminó. Mira tu resultado o empieza otra.")
    turnos = repo.turnos(conversacion_id)
    restantes = _restantes(turnos)
    if restantes == 0:
        raise ErrorApi("SESION_CERRADA", "Ya usaste los 6 turnos. Termina la conversación para ver tu resultado.")
    exigir_cupo(repo, cfg, ahora)
    caso = repo.caso(conv.caso_id)
    if caso is None:
        raise ErrorApi("NO_ENCONTRADO", "No encontramos el caso de esta conversación.")
    repo.soltar()  # nada bloqueado mientras el modelo piensa

    historia = [ciudadano.Turno(t.autor, t.texto) for t in turnos] + [ciudadano.Turno("servidor", texto)]
    try:
        respuesta = ciudadano.responder(cliente, _caso_ciudadano(caso), historia, ultimo=restantes == 1, cfg=cfg)
    except ErrorIA as e:
        raise error_de_ia(repo, perfil, JUEGO, e, ahora) from e

    # Otro mensaje pudo llegar mientras tanto: se revisa con la fila bloqueada antes de guardar.
    _, conv = _conversacion_de(repo, perfil, conversacion_id, bloquear=True)
    if conv.estado != "abierta" or len(repo.turnos(conversacion_id)) != len(turnos):
        repo.registrar_usos(perfil.id, JUEGO, respuesta.usos, ahora)
        repo.confirmar()
        raise ErrorApi("SESION_CERRADA", "La conversación cambió mientras escribías. Vuelve a abrirla.")
    n = len(turnos)
    repo.agregar_turno(conversacion_id, n, "servidor", texto, None, ahora)
    repo.agregar_turno(conversacion_id, n + 1, "ciudadano", respuesta.mensaje, respuesta.valor_animo, ahora)
    repo.actualizar_animo(conversacion_id, respuesta.valor_animo)
    repo.registrar_usos(perfil.id, JUEGO, respuesta.usos, ahora)
    repo.confirmar()
    return ConversacionRespuesta(
        turno_servidor=TurnoSalida(n=n, autor="servidor", texto=texto),
        turno_ciudadano=TurnoSalida(n=n + 1, autor="ciudadano", texto=respuesta.mensaje,
                                    animo=_animo(respuesta.valor_animo)),
        animo=_animo(respuesta.valor_animo),
        fin=respuesta.fin,
        turnos_restantes=restantes - 1,
    )


def _material(caso: FilaCaso, turnos: list[FilaTurno]) -> str:
    perfil = caso.perfil or {}
    datos = "\n".join([
        f"Título: {evaluador.como_dato(caso.titulo)}",
        f"Canal: {caso.canal}",
        f"Cómo llega la persona: {evaluador.como_dato(', '.join(f'{k}: {v}' for k, v in perfil.items()))}",
    ])
    lineas = [f'<turno n="{t.n}" autor="{t.autor}">{evaluador.como_dato(t.texto)}</turno>' for t in turnos]
    return f"<caso>\n{datos}\n</caso>\n\n<conversacion>\n" + "\n".join(lineas) + "\n</conversacion>"


@router.post("/{conversacion_id}/calificar", response_model=ConversacionResultado)
def calificar(
    conversacion_id: UUID,
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioJuegosIA = Depends(repositorio_juegos_ia),
    motor: RepositorioMotor = Depends(repositorio_motor),
    cliente: Any = Depends(cliente_juegos_ia),
    cfg: ConfigJuegosIA = Depends(config_juegos_ia),
    ahora: datetime = Depends(ahora_utc),
) -> ConversacionResultado:
    """Califica la conversación con la rúbrica. Se permite aunque el cupo del día se haya acabado: la persona ya
    conversó. Los criterios inciertos no mueven el motor."""
    servidor_id, conv = _conversacion_de(repo, perfil, conversacion_id)
    if conv.estado == "calificada" and conv.calificacion:
        return ConversacionResultado.model_validate(conv.calificacion)
    exigir_cliente(cliente)
    turnos = repo.turnos(conversacion_id)
    if not any(t.autor == "servidor" for t in turnos):
        raise ErrorApi("VALIDACION", "Escríbele al menos un mensaje al ciudadano antes de terminar.")
    caso = repo.caso(conv.caso_id)
    rubrica = repo.rubrica()
    if caso is None or not rubrica:
        raise ErrorApi("NO_DISPONIBLE", "La rúbrica o el caso todavía no están cargados. Avísale al equipo técnico.")
    repo.soltar()

    escrito = "\n".join(t.texto for t in turnos if t.autor == "servidor")
    try:
        calificacion = evaluador.evaluar(
            cliente,
            criterios=evaluador.criterios_de_rubrica(rubrica),
            tarea=evaluador.TAREA_CONVERSACION,
            material=_material(caso, turnos),
            texto_de_la_persona=escrito,
            fuentes=caso.fuentes,
            cfg=cfg,
        )
    except ErrorIA as e:
        raise error_de_ia(repo, perfil, JUEGO, e, ahora) from e

    _, conv = _conversacion_de(repo, perfil, conversacion_id, bloquear=True)
    repo.registrar_usos(perfil.id, JUEGO, calificacion.usos, ahora)
    if conv.estado == "calificada" and conv.calificacion:  # otra solicitud la calificó mientras tanto
        repo.confirmar()
        return ConversacionResultado.model_validate(conv.calificacion)

    objetivo = set(caso.habilidades) | ({conv.habilidad_id} if conv.habilidad_id else set())
    criterios_de = {h: c for h, c in motor.criterios(sorted(objetivo)).items() if c}
    aciertos, total, cambios = cerrar_juego(motor, perfil, servidor_id, JUEGO, conv.momento,
                                            calificacion.criterios, criterios_de, ahora)
    resultado = ConversacionResultado(
        conversacion_id=conversacion_id,
        momento=conv.momento,
        animo=_animo(conv.animo),
        criterios=[c.como_dict() for c in calificacion.criterios],
        comentario=calificacion.comentario,
        intento_manipulacion=calificacion.intento_manipulacion,
        aciertos=aciertos,
        total=total,
        habilidades=cambios,
    )
    repo.guardar_calificacion(conversacion_id, resultado.model_dump(mode="json"), ahora)
    repo.confirmar()
    return resultado

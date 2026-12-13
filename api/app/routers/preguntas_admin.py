"""Banco de preguntas para el admin (HAC-24, SPEC §5.1, §7 y §14).

GET   /v1/admin/preguntas?estado=&origen=&q=   admin, también el demo -> lista_preguntas_admin
POST  /v1/admin/preguntas                      admin no demo          -> pregunta_admin (201)
PATCH /v1/admin/preguntas/{id}                 admin no demo          -> pregunta_admin

`cita_verificada` la calcula siempre la API (nunca la manda el front). Aprobar sin la cita verificada da
VALIDACION, y la base también lo impide (`preguntas_aprobada_con_cita_check`).

El grupo no se escribe a mano: es la dimensión de la habilidad (SPEC §4, «Dos ejes»). Una pregunta nueva lleva
habilidad, y una aprobada también (`preguntas_aprobada_con_habilidad_check`, migración 0009): solo un borrador de
la IA puede quedar sin ella hasta que alguien la elija.
"""

from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import requiere_no_demo, requiere_rol
from app.db import modelos as m
from app.db.sesion import obtener_sesion
from app.errores import ErrorApi
from app.esquemas import Perfil
from app.preguntas import datos
from app.preguntas.esquemas import (
    CambioPregunta,
    EstadoPregunta,
    ListaPreguntasAdmin,
    NuevaPregunta,
    OrigenPregunta,
    PreguntaAdmin,
    revisar_opciones,
)

router = APIRouter(prefix="/v1/admin", tags=["banco de preguntas"])

solo_admin = requiere_rol("admin")

SIN_CITA = (
    "La cita no aparece tal cual en su documento, así que la pregunta no se puede aprobar. "
    "Corrige la cita o guárdala como borrador."
)
NO_CUMPLE = "La pregunta no cumple las reglas del banco. Revisa las opciones, la correcta y las fuentes."
SIN_HABILIDAD = "Elige la habilidad que entrena la pregunta antes de aprobarla."


def _revisar(sesion: Session, tipo: str, opciones: list[str], correcta: int, habilidad: str | None) -> str | None:
    """Reglas que el schema no alcanza a decir con un solo campo: VALIDACION con un mensaje claro. Devuelve la
    dimensión de la habilidad (el grupo de la pregunta), o None si no llega habilidad."""
    mensaje = revisar_opciones(tipo, opciones, correcta)
    if mensaje:
        raise ErrorApi("VALIDACION", mensaje)
    if habilidad is None:
        return None
    dimension = datos.dimension_de_habilidad(sesion, habilidad)
    if dimension is None:
        raise ErrorApi("VALIDACION", f"No existe la habilidad «{habilidad}».")
    return dimension


def _guardar(sesion: Session, pregunta: m.Pregunta) -> PreguntaAdmin:
    """Commit y la pregunta como quedó (con las fechas que pone la base). Si la base rechaza la fila por una de
    sus reglas (opciones, correcta, fuentes o aprobada sin cita), responde VALIDACION y no guarda nada."""
    try:
        sesion.commit()
    except IntegrityError as e:
        sesion.rollback()
        raise ErrorApi("VALIDACION", NO_CUMPLE) from e
    sesion.refresh(pregunta)
    return datos.pregunta_admin(pregunta)


@router.get("/preguntas", response_model=ListaPreguntasAdmin, dependencies=[Depends(solo_admin)])
def listar_preguntas(
    estado: EstadoPregunta | None = None,
    origen: OrigenPregunta | None = None,
    q: str | None = Query(
        None, max_length=100, description="Busca en el enunciado, la explicación, el id, el curso y la habilidad."
    ),
    sesion: Session = Depends(obtener_sesion),
) -> ListaPreguntasAdmin:
    return ListaPreguntasAdmin(
        preguntas=datos.listar(sesion, estado, origen, q),
        conteo=datos.contar_por_estado(sesion),
    )


@router.post(
    "/preguntas",
    response_model=PreguntaAdmin,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(solo_admin)],
)
def crear_pregunta(
    nueva: NuevaPregunta,
    quien: Perfil = Depends(requiere_no_demo),
    sesion: Session = Depends(obtener_sesion),
) -> PreguntaAdmin:
    """Un admin la escribe a mano (origen `manual`). Puede nacer aprobada si su cita está verificada. El grupo
    sale de la habilidad."""
    grupo = _revisar(sesion, nueva.tipo, nueva.opciones, nueva.correcta, nueva.habilidad)
    fuentes = [f.como_json() for f in nueva.fuentes]
    verificada = datos.cita_verificada(sesion, fuentes)
    if nueva.estado == "aprobada" and not verificada:
        raise ErrorApi("VALIDACION", SIN_CITA)
    pregunta = m.Pregunta(
        id=f"manual-{uuid4().hex[:12]}",
        tipo=nueva.tipo,
        enunciado=nueva.enunciado,
        opciones=nueva.opciones,
        correcta=nueva.correcta,
        explicacion=nueva.explicacion,
        fuentes=fuentes,
        estado=nueva.estado,
        origen="manual",
        grupo=grupo,
        habilidad_id=nueva.habilidad,
        curso=nueva.curso,
        imagen=nueva.imagen.como_json() if nueva.imagen else None,
        documento_id=None,  # solo las de la IA dicen de qué documento salieron
        cita_verificada=verificada,
        dificultad_b=nueva.dificultad_b,
        creada_por=quien.id,
        # Quien la escribe y la deja aprobada ya la revisó.
        revisada_por=quien.id if nueva.estado == "aprobada" else None,
    )
    sesion.add(pregunta)
    return _guardar(sesion, pregunta)


# Campos del contrato que se guardan con otro nombre o forma en la tabla.
COLUMNA = {"habilidad": "habilidad_id"}


@router.patch("/preguntas/{id}", response_model=PreguntaAdmin, dependencies=[Depends(solo_admin)])
def cambiar_pregunta(
    id: str,
    cambio: CambioPregunta,
    quien: Perfil = Depends(requiere_no_demo),
    sesion: Session = Depends(obtener_sesion),
) -> PreguntaAdmin:
    """Aprobar, descartar o editar. Siempre recalcula `cita_verificada` y guarda `revisada_por` y `actualizada`.
    Si la pregunta tiene habilidad, el grupo es su dimensión; aprobarla sin habilidad da VALIDACION."""
    pregunta = datos.leer_para_cambio(sesion, id)
    if pregunta is None:
        raise ErrorApi("NO_ENCONTRADO", "No encontramos esa pregunta.")
    nuevos: dict[str, Any] = {}
    for campo in cambio.model_fields_set:
        valor = getattr(cambio, campo)
        if campo == "fuentes":
            valor = [f.como_json() for f in valor]
        elif campo == "imagen" and valor is not None:
            valor = valor.como_json()
        nuevos[COLUMNA.get(campo, campo)] = valor

    def valor(columna: str) -> Any:
        return nuevos[columna] if columna in nuevos else getattr(pregunta, columna)

    habilidad = valor("habilidad_id")
    grupo = _revisar(sesion, valor("tipo"), valor("opciones"), valor("correcta"), habilidad)
    if grupo is not None and grupo != valor("grupo"):
        nuevos["grupo"] = grupo  # el grupo sale de la habilidad, aunque llegue otro
    if valor("estado") == "aprobada" and habilidad is None:
        raise ErrorApi("VALIDACION", SIN_HABILIDAD)
    verificada = datos.cita_verificada(sesion, valor("fuentes"))
    if valor("estado") == "aprobada" and not verificada:
        raise ErrorApi("VALIDACION", SIN_CITA)
    for columna, nuevo in nuevos.items():
        setattr(pregunta, columna, nuevo)
    pregunta.cita_verificada = verificada
    pregunta.revisada_por = quien.id
    pregunta.actualizada = func.now()
    return _guardar(sesion, pregunta)

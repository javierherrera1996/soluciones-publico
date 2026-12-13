"""Acceso a datos de /v1/admin/preguntas. Funciones pequeñas que reciben la `Session`; no hacen commit."""

from collections.abc import Callable, Iterable, Mapping
from typing import Any
from uuid import UUID

from sqlalchemy import Select, case, func, or_, select
from sqlalchemy.orm import Session

from app.db import modelos as m
from app.preguntas.citas import fuentes_verificadas
from app.preguntas.esquemas import ConteoPreguntas, PreguntaAdmin

# Los borradores primero: son los que esperan revisión. Luego las aprobadas y al final las descartadas.
ORDEN_ESTADO = case({"borrador": 0, "aprobada": 1, "descartada": 2}, value=m.Pregunta.estado, else_=3)


def pregunta_admin(fila: m.Pregunta) -> PreguntaAdmin:
    """La fila de `preguntas` en el formato `pregunta_admin` (la columna `habilidad_id` sale como `habilidad`)."""
    return PreguntaAdmin(
        id=fila.id,
        tipo=fila.tipo,
        enunciado=fila.enunciado,
        opciones=fila.opciones,
        habilidad=fila.habilidad_id,
        curso=fila.curso,
        imagen=fila.imagen,
        correcta=fila.correcta,
        explicacion=fila.explicacion,
        fuentes=fila.fuentes,
        estado=fila.estado,
        origen=fila.origen,
        grupo=fila.grupo,
        documento_id=fila.documento_id,
        cita_verificada=fila.cita_verificada,
        creada=fila.creada,
        actualizada=fila.actualizada,
        dificultad_b=fila.dificultad_b,
    )


def consulta_lista(estado: str | None = None, origen: str | None = None, q: str | None = None) -> Select:
    """Preguntas filtradas por estado y origen. `q` busca, sin distinguir mayúsculas, en el enunciado, la
    explicación, el id, el curso y la habilidad; `%` y `_` cuentan como letras.
    Orden: borradores, aprobadas y descartadas; dentro de cada grupo, la que cambió más reciente primero."""
    consulta = select(m.Pregunta)
    if estado:
        consulta = consulta.where(m.Pregunta.estado == estado)
    if origen:
        consulta = consulta.where(m.Pregunta.origen == origen)
    texto = (q or "").strip()
    if texto:
        columnas = (m.Pregunta.enunciado, m.Pregunta.explicacion, m.Pregunta.id, m.Pregunta.curso, m.Pregunta.habilidad_id)
        consulta = consulta.where(or_(*(c.icontains(texto, autoescape=True) for c in columnas)))
    return consulta.order_by(ORDEN_ESTADO, m.Pregunta.actualizada.desc(), m.Pregunta.id)


def listar(sesion: Session, estado: str | None = None, origen: str | None = None, q: str | None = None) -> list[PreguntaAdmin]:
    return [pregunta_admin(f) for f in sesion.scalars(consulta_lista(estado, origen, q)).all()]


def contar_por_estado(sesion: Session) -> ConteoPreguntas:
    """Cuántas preguntas hay en total y por estado, sin filtros."""
    por_estado: dict[str, int] = dict(sesion.execute(select(m.Pregunta.estado, func.count()).group_by(m.Pregunta.estado)).all())
    borrador, aprobada, descartada = (por_estado.get(e, 0) for e in ("borrador", "aprobada", "descartada"))
    return ConteoPreguntas(todas=borrador + aprobada + descartada, borrador=borrador, aprobada=aprobada, descartada=descartada)


def leer_para_cambio(sesion: Session, id_: str) -> m.Pregunta | None:
    """Lee la pregunta y la bloquea hasta el commit, para que dos revisiones a la vez no se pisen."""
    return sesion.scalars(select(m.Pregunta).where(m.Pregunta.id == id_).with_for_update()).first()


def existe_habilidad(sesion: Session, habilidad_id: str) -> bool:
    return sesion.scalar(select(m.Habilidad.id).where(m.Habilidad.id == habilidad_id)) is not None


def dimension_de_habilidad(sesion: Session, habilidad_id: str) -> str | None:
    """La dimensión de la habilidad (`habilidades.dimension`): es el `grupo` de sus preguntas. None si no existe."""
    return sesion.scalar(select(m.Habilidad.dimension).where(m.Habilidad.id == habilidad_id))


def buscador_de_documentos(sesion: Session) -> Callable[[str], str | None]:
    """Función que da el texto de un documento por su id (None si no existe), para `fuentes_verificadas`.
    Guarda cada texto ya leído: una pregunta puede citar varias veces el mismo documento."""
    leidos: dict[str, str | None] = {}

    def texto_de_documento(documento_id: str) -> str | None:
        if documento_id not in leidos:
            try:
                id_ = UUID(documento_id)
            except ValueError:
                leidos[documento_id] = None
            else:
                leidos[documento_id] = sesion.scalar(select(m.Documento.texto).where(m.Documento.id == id_))
        return leidos[documento_id]

    return texto_de_documento


def cita_verificada(sesion: Session, fuentes: Iterable[Mapping[str, Any]]) -> bool:
    """`cita_verificada` de una pregunta (SPEC §7): la calcula siempre la API con `app/preguntas/citas.py`."""
    return fuentes_verificadas(fuentes, buscador_de_documentos(sesion))

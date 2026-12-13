"""Acceso a la base de /v1/admin/documentos (HAC-27): documentos y las preguntas que propone la IA.

Consultas pequeñas sobre la `Session` de la solicitud. Nada aquí confirma la transacción salvo `confirmar()`:
la ruta decide cuándo. Las escrituras van con las tablas (Core), no con objetos del ORM.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID, uuid4

from fastapi import Depends
from sqlalchemy import insert, select, update
from sqlalchemy.orm import Session

from app.agentes.creador_preguntas import Habilidad, PreguntaPropuesta
from app.agentes.esquemas import Documento
from app.db.modelos import Documento as DocumentoBD
from app.db.modelos import Habilidad as HabilidadBD
from app.db.modelos import Pregunta
from app.db.sesion import obtener_sesion

DOCUMENTOS, PREGUNTAS = DocumentoBD.__table__, Pregunta.__table__
COLUMNAS = (
    DOCUMENTOS.c.id,
    DOCUMENTOS.c.titulo,
    DOCUMENTOS.c.estado,
    DOCUMENTOS.c.creado,
    DOCUMENTOS.c.preguntas_generadas,
    DOCUMENTOS.c.error,
)
MAX_EXISTENTES = 30  # enunciados que se le pasan al modelo para que no repita


@dataclass(frozen=True)
class DocumentoConTexto:
    id: UUID
    titulo: str
    texto: str
    estado: str
    preguntas_generadas: int


def nuevo_id_pregunta() -> str:
    """Id de una pregunta de la IA: «ia-» y 12 letras al azar (cabe en el patrón de `pregunta_admin`)."""
    return f"ia-{uuid4().hex[:12]}"


class RepositorioDocumentos:
    def __init__(self, sesion: Session):
        self.sesion = sesion

    def listar(self) -> list[Documento]:
        consulta = select(*COLUMNAS).order_by(DOCUMENTOS.c.creado.desc(), DOCUMENTOS.c.id)
        return [Documento.model_validate(dict(f)) for f in self.sesion.execute(consulta).mappings()]

    def documento(self, id_: UUID) -> Documento | None:
        fila = self.sesion.execute(select(*COLUMNAS).where(DOCUMENTOS.c.id == id_)).mappings().first()
        return Documento.model_validate(dict(fila)) if fila else None

    def crear(self, titulo: str, texto: str, subido_por: UUID) -> Documento:
        sentencia = insert(DOCUMENTOS).values(
            id=uuid4(), titulo=titulo, texto=texto, estado="listo", preguntas_generadas=0, subido_por=subido_por
        )
        fila = self.sesion.execute(sentencia.returning(*COLUMNAS)).mappings().one()
        return Documento.model_validate(dict(fila))

    def con_texto(self, id_: UUID) -> DocumentoConTexto | None:
        c = DOCUMENTOS.c
        consulta = select(c.id, c.titulo, c.texto, c.estado, c.preguntas_generadas).where(c.id == id_)
        fila = self.sesion.execute(consulta).first()
        return DocumentoConTexto(*fila) if fila else None

    def poner_estado(self, id_: UUID, estado: str, error: str | None = None) -> None:
        self.sesion.execute(update(DOCUMENTOS).where(DOCUMENTOS.c.id == id_).values(estado=estado, error=error))

    def habilidades(self) -> list[Habilidad]:
        filas = self.sesion.execute(select(HabilidadBD.id, HabilidadBD.nombre).order_by(HabilidadBD.id)).all()
        return [Habilidad(id=f.id, nombre=f.nombre) for f in filas]

    def enunciados(self, documento_id: UUID) -> list[str]:
        """Los enunciados más recientes que ya hay sobre este documento, para que la IA no los repita."""
        consulta = (
            select(Pregunta.enunciado)
            .where(Pregunta.documento_id == documento_id)
            .order_by(Pregunta.creada.desc(), Pregunta.id)
            .limit(MAX_EXISTENTES)
        )
        return list(self.sesion.execute(consulta).scalars())

    def guardar_preguntas(
        self, documento_id: UUID, propuestas: Sequence[PreguntaPropuesta], creada_por: UUID
    ) -> int:
        """Guarda las preguntas de la IA: siempre en borrador y con origen «ia» (D22). Suma las nuevas a
        `preguntas_generadas` y deja el documento listo y sin error. Devuelve cuántas guardó."""
        filas = [
            {
                "id": nuevo_id_pregunta(),
                "tipo": p.datos.tipo,
                "enunciado": p.datos.enunciado,
                "opciones": p.datos.opciones,
                "correcta": p.datos.correcta,
                "explicacion": p.datos.explicacion,
                "fuentes": [f.model_dump(mode="json") for f in p.datos.fuentes],
                "estado": "borrador",
                "origen": "ia",
                "grupo": p.datos.grupo,
                "habilidad_id": p.datos.habilidad,
                "curso": None,
                "imagen": None,  # NULL de SQL (la columna usa none_as_null), no el null de JSON
                "documento_id": documento_id,
                "cita_verificada": p.cita_verificada,
                "dificultad_b": p.datos.dificultad_b,
                "creada_por": creada_por,
            }
            for p in propuestas
        ]
        if filas:
            self.sesion.execute(insert(PREGUNTAS), filas)
        self.sesion.execute(
            update(DOCUMENTOS)
            .where(DOCUMENTOS.c.id == documento_id)
            .values(estado="listo", error=None, preguntas_generadas=DOCUMENTOS.c.preguntas_generadas + len(filas))
        )
        return len(filas)

    def confirmar(self) -> None:
        self.sesion.commit()

    def deshacer(self) -> None:
        self.sesion.rollback()


def repositorio_documentos(sesion: Session = Depends(obtener_sesion)) -> RepositorioDocumentos:
    """Dependencia de FastAPI. En las pruebas se puede reemplazar con `app.dependency_overrides`."""
    return RepositorioDocumentos(sesion)


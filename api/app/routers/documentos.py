"""Documentos y creador de preguntas con IA (HAC-27, SPEC §5.1, §7 y §14).

GET  /v1/admin/documentos               admin, también el demo -> lista_documentos
POST /v1/admin/documentos               admin no demo          -> documento (201)
POST /v1/admin/documentos/{id}/generar  admin no demo          -> documento; sin ANTHROPIC_API_KEY, NO_DISPONIBLE

Al subir, un texto que parezca traer datos personales (correo, teléfono o cédula) se rechaza con VALIDACION:
al modelo no le llegan datos personales. Al generar, las preguntas de la IA quedan siempre en borrador, con
origen «ia», y las aprueba una persona (D22). Si la IA falla, el documento queda en «error» con el mensaje, y la
ruta lo devuelve así (200): el error es del documento, no de la solicitud.
"""

import logging
from functools import lru_cache
from typing import Any
from uuid import UUID

import anthropic
from fastapi import APIRouter, Depends, status

from app.agentes.creador_preguntas import (
    ConfigCreador,
    DocumentoParaIA,
    ErrorCreador,
    config_creador,
    crear_preguntas,
)
from app.agentes.datos_personales import buscar_dato_personal, mensaje_dato_personal
from app.agentes.esquemas import Documento, ListaDocumentos, NuevoDocumento
from app.agentes.repositorio_documentos import RepositorioDocumentos, repositorio_documentos
from app.auth import requiere_no_demo, requiere_rol, usuario_actual
from app.config import Config, config
from app.errores import ErrorApi
from app.esquemas import Perfil

log = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/admin/documentos", tags=["documentos"])
solo_admin = requiere_rol("admin")

MENSAJE_FALLA_INTERNA = "Algo salió mal al guardar las preguntas. Intenta generar de nuevo."


@lru_cache(maxsize=1)
def _cliente(llave: str, timeout_s: float) -> anthropic.Anthropic:
    # Sin reintentos del SDK: cada reintento puede tardar lo mismo y Vercel corta la función hacia los 50 s.
    return anthropic.Anthropic(api_key=llave, timeout=timeout_s, max_retries=0)


def cliente_ia(ajustes: Config = Depends(config), cfg: ConfigCreador = Depends(config_creador)) -> Any:
    """Dependencia: el cliente de Anthropic con ANTHROPIC_API_KEY, o None si no está configurada.
    En las pruebas se reemplaza con un cliente falso: nunca se llama a la IA de verdad."""
    llave = ajustes.anthropic_api_key.strip()
    return _cliente(llave, cfg.creador_timeout_s) if llave else None


@router.get("", response_model=ListaDocumentos)
def listar_documentos(
    _: Perfil = Depends(solo_admin),
    repo: RepositorioDocumentos = Depends(repositorio_documentos),
) -> ListaDocumentos:
    """Los documentos, del más reciente al más viejo, sin su texto. La cuenta demo también los ve."""
    return ListaDocumentos(documentos=repo.listar())


@router.post(
    "",
    response_model=Documento,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(solo_admin), Depends(requiere_no_demo)],
)
def subir_documento(
    nuevo: NuevoDocumento,
    quien: Perfil = Depends(usuario_actual),
    repo: RepositorioDocumentos = Depends(repositorio_documentos),
) -> Documento:
    """Guarda un texto para sacar preguntas. Rechaza con VALIDACION lo que parezca traer datos personales."""
    dato = buscar_dato_personal(f"{nuevo.titulo}\n{nuevo.texto}")
    if dato:
        raise ErrorApi("VALIDACION", mensaje_dato_personal(dato))
    documento = repo.crear(nuevo.titulo, nuevo.texto, quien.id)
    repo.confirmar()
    return documento


@router.post(
    "/{id}/generar",
    response_model=Documento,
    dependencies=[Depends(solo_admin), Depends(requiere_no_demo)],
)
def generar_preguntas(
    id: UUID,
    quien: Perfil = Depends(usuario_actual),
    repo: RepositorioDocumentos = Depends(repositorio_documentos),
    cliente: Any = Depends(cliente_ia),
    cfg: ConfigCreador = Depends(config_creador),
) -> Documento:
    """La IA propone preguntas sobre el documento y quedan en borrador. Cada llamada usa el trozo siguiente del
    documento (según las preguntas que ya propuso) y tarda unos 30 segundos."""
    if cliente is None:
        raise ErrorApi("NO_DISPONIBLE")
    documento = repo.con_texto(id)
    if documento is None:
        raise ErrorApi("NO_ENCONTRADO", "No encontramos ese documento.")
    habilidades = repo.habilidades()
    existentes = repo.enunciados(id)
    # Se confirma «procesando» antes de llamar a la IA: así la lista lo muestra y no queda una conexión abierta
    # a la base mientras el modelo escribe.
    repo.poner_estado(id, "procesando")
    repo.confirmar()

    try:
        resultado = crear_preguntas(
            cliente,
            DocumentoParaIA(documento.id, documento.titulo, documento.texto),
            habilidades,
            existentes=existentes,
            trozo=documento.preguntas_generadas // cfg.creador_preguntas_por_llamada,
            cfg=cfg,
        )
        repo.guardar_preguntas(id, resultado.preguntas, quien.id)
        repo.confirmar()
    except ErrorCreador as e:
        _marcar_error(repo, id, e.mensaje)
    except Exception:
        log.exception("documentos: falló la generación del documento %s", id)
        _marcar_error(repo, id, MENSAJE_FALLA_INTERNA)

    actualizado = repo.documento(id)
    if actualizado is None:  # lo borraron mientras la IA escribía
        raise ErrorApi("NO_ENCONTRADO", "No encontramos ese documento.")
    return actualizado


def _marcar_error(repo: RepositorioDocumentos, id_: UUID, mensaje: str) -> None:
    repo.deshacer()
    repo.poner_estado(id_, "error", mensaje)
    repo.confirmar()

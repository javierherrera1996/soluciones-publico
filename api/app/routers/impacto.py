"""Confianza e impacto para el admin (HAC-33 a HAC-36, SPEC §8.5).

GET /v1/admin/impacto?fuente=todos|sinteticos|reales      admin, también el demo -> impacto_panel
GET /v1/admin/impacto/csv?fuente=todos|sinteticos|reales  admin, también el demo -> text/csv con los agregados

Solo agregados de 10 personas o más; nada por persona. Si hay jugadores sintéticos, la respuesta lo dice
(`datos_sinteticos` y `aviso`) y el CSV también, en cada fila.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.auth import requiere_rol
from app.db.sesion import obtener_sesion
from app.esquemas import Perfil
from app.impacto import datos
from app.impacto.panel import construir_panel, panel_csv

router = APIRouter(prefix="/v1/admin/impacto", tags=["impacto"])

solo_admin = requiere_rol("admin")


def _panel(sesion: Session, fuente: datos.Fuente) -> dict:
    return construir_panel(datos.cargar(sesion, fuente), fuente, datetime.now(UTC))


@router.get("", summary="Índices, comparación por sorteo, 2SLS, ITT y gemelos, todo agregado")
def panel(
    fuente: datos.Fuente = "todos",
    _: Perfil = Depends(solo_admin),
    sesion: Session = Depends(obtener_sesion),
) -> dict:
    return _panel(sesion, fuente)


@router.get("/csv", summary="Los mismos agregados en CSV (sin conexión a Power BI)", response_class=Response)
def exportar(
    fuente: datos.Fuente = "todos",
    _: Perfil = Depends(solo_admin),
    sesion: Session = Depends(obtener_sesion),
) -> Response:
    texto = panel_csv(_panel(sesion, fuente))
    return Response(
        content="﻿" + texto,  # BOM: Excel abre bien las tildes
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="impacto_agregados.csv"'},
    )

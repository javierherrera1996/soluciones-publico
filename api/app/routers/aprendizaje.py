"""Panel de aprendizaje del admin (HAC-44; SPEC §5.1 y §7.1). Rol admin (también la cuenta demo de admin: solo lee).

Solo agregados de 10 personas o más. Los jugadores sintéticos de la demo entran por defecto, marcados con el aviso
«Datos sintéticos de demostración»; con `?sinteticos=excluir` el panel muestra solo personas reales.
"""

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from app.auth import requiere_rol
from app.gamificacion.servicio import ahora_utc
from app.panel import servicio
from app.panel.esquemas import PanelAprendizaje
from app.panel.repositorio import RepositorioPanel, repositorio_panel
from app.panel.servicio import OpcionSinteticos

router = APIRouter(prefix="/v1/panel", tags=["panel"], dependencies=[Depends(requiere_rol("admin"))])


@router.get("/aprendizaje", response_model=PanelAprendizaje)
def aprendizaje(
    sinteticos: OpcionSinteticos = Query("incluir"),
    repo: RepositorioPanel = Depends(repositorio_panel),
    ahora: datetime = Depends(ahora_utc),
) -> PanelAprendizaje:
    """Uso, práctica semanal por entidad, dominio por dimensión y por habilidad, recordación y juegos más jugados."""
    return servicio.panel(repo, ahora, sinteticos)


@router.get("/aprendizaje.csv", response_class=Response)
def aprendizaje_csv(
    sinteticos: OpcionSinteticos = Query("incluir"),
    repo: RepositorioPanel = Depends(repositorio_panel),
    ahora: datetime = Depends(ahora_utc),
) -> Response:
    """Los mismos agregados en CSV (sin Power BI: el archivo se abre en cualquier hoja de cálculo)."""
    texto = servicio.a_csv(servicio.panel(repo, ahora, sinteticos))
    return Response(
        content="﻿" + texto,  # BOM: Excel abre bien las tildes
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="aprendizaje.csv"'},
    )

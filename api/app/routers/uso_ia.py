"""Medidor de uso de la IA para el admin: `GET /v1/admin/uso-ia/hoy`.

Lo que se gastó hoy (día de Bogotá) en llamadas a Claude frente al tope diario (`IA_LIMITE_DIARIO_USD`), con las
llamadas y el gasto de cada tarea. Sale de la tabla `uso_ia` y devuelve solo agregados: ninguna persona ni texto.
Solo el rol admin (también el demo, que solo lee).
"""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.agentes.costo import BOGOTA, ConfigJuegosIA, config_juegos_ia, inicio_del_dia
from app.auth import requiere_rol
from app.motor.servicio import ahora_utc
from app.uso_ia.repositorio import RepositorioUsoIA, repositorio_uso_ia

router = APIRouter(prefix="/v1/admin/uso-ia", tags=["admin"])
solo_admin = requiere_rol("admin")


class TareaUsoIA(BaseModel):
    tarea: str
    llamadas: int = Field(ge=0)
    gasto_usd: float = Field(ge=0)


class UsoIAHoy(BaseModel):
    fecha: str
    gasto_usd: float = Field(ge=0)
    tope_usd: float = Field(ge=0)
    llamadas: int = Field(ge=0)
    por_tarea: list[TareaUsoIA]


@router.get("/hoy", response_model=UsoIAHoy, dependencies=[Depends(solo_admin)])
def uso_de_hoy(
    repo: RepositorioUsoIA = Depends(repositorio_uso_ia),
    cfg: ConfigJuegosIA = Depends(config_juegos_ia),
    ahora: datetime = Depends(ahora_utc),
) -> UsoIAHoy:
    filas = sorted(repo.por_tarea_desde(inicio_del_dia(ahora)), key=lambda f: (-f.gasto_usd, f.tarea))
    tareas = [TareaUsoIA(tarea=f.tarea, llamadas=f.llamadas, gasto_usd=round(f.gasto_usd, 6)) for f in filas]
    return UsoIAHoy(
        fecha=ahora.astimezone(BOGOTA).date().isoformat(),
        gasto_usd=round(sum(f.gasto_usd for f in filas), 6),
        tope_usd=cfg.ia_limite_diario_usd,
        llamadas=sum(f.llamadas for f in filas),
        por_tarea=tareas,
    )

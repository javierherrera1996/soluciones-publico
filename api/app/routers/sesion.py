"""La sesión diaria y el progreso por dimensión (agente T; SPEC §5.1, §8.5 y §8.6; contratos/README.md).

Solo el rol usuario, como las preguntas: cada persona ve solo lo suyo (su servidor sale de su perfil).
"""

from datetime import datetime

from fastapi import APIRouter, Depends

from app.auth import requiere_rol
from app.esquemas import Perfil
from app.motor.config import ConfigMotor, config_motor
from app.motor.esquemas import DominioDimensiones
from app.motor.repositorio import RepositorioMotor, repositorio_motor
from app.motor.servicio import ahora_utc, dominio_por_dimension
from app.sesion.esquemas import SesionHoy
from app.sesion.repositorio import RepositorioSesion, repositorio_sesion
from app.sesion.servicio import sesion_de_hoy

router = APIRouter(prefix="/v1", tags=["sesion"])
solo_usuario = requiere_rol("usuario")


@router.get("/sesion/hoy", response_model=SesionHoy)
def sesion_hoy(
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioSesion = Depends(repositorio_sesion),
    ahora: datetime = Depends(ahora_utc),
    cfg: ConfigMotor = Depends(config_motor),
) -> SesionHoy:
    """El plan de hoy: calentamiento, reto y bonus, cada uno con su juego, su habilidad, su pantalla y si ya se
    hizo. El mismo plan todo el día (hora de Bogotá). Puede sugerir una pausa activa."""
    return sesion_de_hoy(repo, perfil, ahora, cfg)


@router.get("/yo/dominio", response_model=DominioDimensiones)
def dominio_por_dimensiones(
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioMotor = Depends(repositorio_motor),
) -> DominioDimensiones:
    """Las tres dimensiones con su avance (promedio de P(L) de sus habilidades) y sus habilidades (SPEC §8.5)."""
    return dominio_por_dimension(repo, perfil.id)

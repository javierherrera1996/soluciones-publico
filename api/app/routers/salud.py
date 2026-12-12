"""GET /salud: la API responde y dice si alcanza la base de datos (SPEC §5.1)."""

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import create_engine, text

from app.config import config

router = APIRouter(tags=["salud"])


class Salud(BaseModel):
    estado: str
    db: bool


def base_disponible(url: str) -> bool:
    if not url:
        return False
    motor = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 3})
    try:
        with motor.connect() as conexion:
            conexion.execute(text("select 1"))
        return True
    except Exception:
        return False
    finally:
        motor.dispose()


@router.get("/salud", response_model=Salud)
def salud() -> Salud:
    return Salud(estado="ok", db=base_disponible(config().url_base))

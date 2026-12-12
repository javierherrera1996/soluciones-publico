"""Conexión a la base. En Vercel la API usa el pooler de Supabase en modo transacción (SPEC §12):
sin pool propio (NullPool) y sin sentencias preparadas (prepare_threshold=None)."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.config import config


@lru_cache
def motor() -> Engine:
    return create_engine(
        config().url_base,
        poolclass=NullPool,
        connect_args={"connect_timeout": 5, "prepare_threshold": None},
    )


@lru_cache
def fabrica() -> sessionmaker[Session]:
    return sessionmaker(bind=motor(), expire_on_commit=False)


def obtener_sesion() -> Iterator[Session]:
    """Dependencia de FastAPI: una sesión por solicitud. En pruebas se reemplaza con dependency_overrides."""
    with fabrica()() as sesion:
        yield sesion

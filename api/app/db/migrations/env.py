"""Entorno de Alembic (SPEC §4). La URL sale de DATABASE_URL a través de app.config, nunca de alembic.ini.

En Supabase las migraciones se corren contra el pooler en MODO SESIÓN (puerto 5432), no contra el modo
transacción (puerto 6543) que usa la API en Vercel: el modo transacción no garantiza la misma conexión
entre sentencias y las migraciones necesitan una sesión estable. Mismo host y usuario; solo cambia el puerto:

    cd api
    DATABASE_URL="postgresql://postgres.<ref>:<clave>@<host-del-pooler>:5432/postgres" .venv/bin/alembic upgrade head

Sin conexión (para revisar el SQL): `alembic upgrade head --sql`.
"""

import sys
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool

from app.config import config as config_app
from app.db.modelos import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def url_migraciones() -> str:
    url = config_app().url_base
    if not url:
        raise SystemExit("Falta DATABASE_URL (en el entorno o en api/.env). Ver api/app/db/migrations/env.py.")
    if make_url(url).port == 6543:
        print(
            "Aviso: DATABASE_URL apunta al modo transacción (6543). Las migraciones van por el modo sesión (5432).",
            file=sys.stderr,
        )
    return url


def run_migrations_offline() -> None:
    """Imprime el SQL sin conectarse (`alembic upgrade head --sql`)."""
    context.configure(
        url=url_migraciones(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    motor = create_engine(url_migraciones(), poolclass=NullPool, connect_args={"connect_timeout": 10})
    with motor.connect() as conexion:
        context.configure(connection=conexion, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

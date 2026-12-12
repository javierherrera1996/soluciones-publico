"""Tabla `rubricas`: la rúbrica de autoevaluación en la base (HAC-8).

La API corre en Vercel con raíz `api/` y no puede leer `contenido/rubrica.json` en tiempo de ejecución.
`api/scripts/cargar_contenido.py` valida ese archivo contra `contratos/schemas/rubrica.schema.json` y lo
guarda con id 'principal'; `POST /v1/respuestas` la lee de aquí. Como toda tabla nueva, con RLS y sin políticas.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-12
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CREAR = """
create table public.rubricas (
  id text primary key,
  criterios jsonb not null,
  actualizado timestamptz not null default now()
)"""

RLS = "alter table public.rubricas enable row level security"


def upgrade() -> None:
    op.execute(CREAR)
    op.execute(RLS)


def downgrade() -> None:
    op.execute("drop table public.rubricas")

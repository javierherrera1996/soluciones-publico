"""Registro de la persona y constancia de la autorización de datos (Ley 1581 de 2012).

- `perfiles` gana `entidad`, `canal` y `registro_completo_en` (todas opcionales): lo que la persona declara en el
  paso «Tu registro» de la bienvenida. No toca el disparador `crear_perfil` ni las columnas que este llena.
- `autorizaciones_datos` deja constancia de cada vez que alguien autoriza o retira la autorización. Nunca se
  sobrescribe: retirar agrega una fila con `acepta = false`. Guarda la versión del texto que aceptó y, si llega,
  el user agent recortado. Sin IP.

Aditiva y reversible. Como toda tabla nueva, con RLS y sin políticas: solo la API (DATABASE_URL) lee y escribe.

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-13
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMNAS = (
    "alter table public.perfiles add column entidad text",
    "alter table public.perfiles add column canal text check (canal in ('presencial','telefonico','virtual','escrito'))",
    "alter table public.perfiles add column registro_completo_en timestamptz",
)

CREAR = """
create table public.autorizaciones_datos (
  id bigint generated always as identity primary key,
  perfil_id uuid not null references public.perfiles(id) on delete cascade,
  version_texto text not null,
  acepta boolean not null,
  user_agent text check (char_length(user_agent) <= 300),
  creado timestamptz not null default now()
)"""


def upgrade() -> None:
    for sentencia in COLUMNAS:
        op.execute(sentencia)
    op.execute(CREAR)
    op.execute("alter table public.autorizaciones_datos enable row level security")
    op.execute(
        "create index autorizaciones_datos_perfil_creado_idx on public.autorizaciones_datos (perfil_id, creado)"
    )


def downgrade() -> None:
    op.execute("drop table public.autorizaciones_datos")
    op.execute("alter table public.perfiles drop column registro_completo_en")
    op.execute("alter table public.perfiles drop column canal")
    op.execute("alter table public.perfiles drop column entidad")

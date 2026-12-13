"""Foto del dominio en cada ronda de los juegos de confianza (HAC-34, SPEC §8.5).

`dominio` guarda solo el estado de hoy (una fila por persona y habilidad), así que no sirve para comparar el
dominio de la línea base con el de la semana 8. `fotos_dominio` guarda P(L) de cada habilidad en el momento de
cada ronda (`base`, `semana4`, `semana8`): con ella el 2SLS estima el efecto de practicar sobre el dominio.

Como toda tabla nueva, con RLS y sin políticas: solo la API (DATABASE_URL) lee y escribe.

Revision ID: 0014
Revises: 0011 (juegos rápidos; encadenada después de main)
Create Date: 2026-12-12
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0014"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CREAR = """
create table public.fotos_dominio (
  servidor_id uuid not null references public.servidores(id) on delete cascade,
  ronda text not null check (ronda in ('base','semana4','semana8')),
  habilidad_id text not null references public.habilidades(id),
  p_dominio real not null check (p_dominio between 0 and 1),
  creado timestamptz not null default now(),
  primary key (servidor_id, ronda, habilidad_id)
)"""


def upgrade() -> None:
    op.execute(CREAR)
    op.execute("alter table public.fotos_dominio enable row level security")


def downgrade() -> None:
    op.execute("drop table public.fotos_dominio")

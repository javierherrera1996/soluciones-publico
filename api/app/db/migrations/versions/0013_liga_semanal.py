"""Liga semanal, ranking opcional (HAC-41, D23) y encuesta de satisfacción laboral del servidor.

- `liga_semanal`: en qué división y grupo quedó cada persona real cada semana (lunes de Bogotá). Se crea la
  primera vez que la persona abre su liga en la semana; al pasar a la semana siguiente se guarda cómo le fue
  (`resultado` y `posicion_final`) y de ahí sale su división nueva (ascenso y descenso). Los jugadores sintéticos
  de la demo no se guardan aquí: su división y su XP se derivan de su id.
- `preferencias_juego`: si la persona quiere aparecer en la liga (D23). Sin fila, aparece con su alias.
- `encuesta_satisfaccion`: la encuesta corta de satisfacción laboral (3 ítems de 1 a 5, voluntaria). Cada ítem se
  puede saltar (null); `omitida` es «ahora no». Sirve para el indicador oficial «Satisfacción laboral, antes y
  después» del panel, solo en agregados de 10 o más. Nunca para evaluar a nadie.

La XP, la racha y la meta diaria no necesitan tablas: se calculan con los eventos que ya existen.
Como toda tabla nueva, con RLS y sin políticas: solo la API (DATABASE_URL) lee y escribe.

Revision ID: 0013
Revises: 0009
Create Date: 2026-12-12
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0013"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLAS = ("liga_semanal", "preferencias_juego", "encuesta_satisfaccion")

CREAR_TABLAS = (
    """
create table public.liga_semanal (
  semana date not null,
  servidor_id uuid not null references public.servidores(id) on delete cascade,
  division text not null check (division in ('bronce','plata','oro','diamante')),
  grupo int not null check (grupo >= 0),
  resultado text check (resultado in ('sube','baja','se_queda')),
  posicion_final int check (posicion_final >= 1),
  creado timestamptz not null default now(),
  primary key (semana, servidor_id)
)""",
    """
create table public.preferencias_juego (
  servidor_id uuid primary key references public.servidores(id) on delete cascade,
  en_liga boolean not null default true,
  actualizado timestamptz not null default now()
)""",
    """
create table public.encuesta_satisfaccion (
  id uuid primary key default gen_random_uuid(),
  servidor_id uuid not null references public.servidores(id) on delete cascade,
  preparado smallint check (preparado between 1 and 5),
  valorado smallint check (valorado between 1 and 5),
  satisfecho smallint check (satisfecho between 1 and 5),
  omitida boolean not null default false,
  creado timestamptz not null default now(),
  constraint encuesta_satisfaccion_omitida_check check (not omitida or (preparado is null and valorado is null and satisfecho is null))
)""",
)

INDICES = (
    "create index liga_semanal_grupo_idx on public.liga_semanal (semana, division, grupo)",
    "create index liga_semanal_servidor_idx on public.liga_semanal (servidor_id, semana)",
    "create index encuesta_satisfaccion_servidor_idx on public.encuesta_satisfaccion (servidor_id, creado)",
)

RLS = tuple(f"alter table public.{t} enable row level security" for t in TABLAS)


def upgrade() -> None:
    for sentencia in (*CREAR_TABLAS, *INDICES, *RLS):
        op.execute(sentencia)


def downgrade() -> None:
    for tabla in reversed(TABLAS):
        op.execute(f"drop table public.{tabla}")

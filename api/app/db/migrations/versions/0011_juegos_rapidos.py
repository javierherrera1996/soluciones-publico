"""Juegos sin IA (¿Qué le faltó?, Termómetro y La fila): sus casos y lo que respondió cada persona.

- `juegos_items`: los casos de cada juego. `contenido` es el ítem completo (formato `juego_<juego>_contenido`, con la
  respuesta, las explicaciones y las citas del Manual); al usuario llega sin lo que revela la respuesta. Lo llena
  `scripts/cargar_juegos.py` desde `contenido/juegos/<juego>.json`. Al usuario solo llegan los `aprobado`.
- `juegos_respuestas`: cada partida calificada, para no repetir un caso en 7 días y para el detalle por persona.
  Los aciertos por habilidad van al motor (`dominio`) y el resumen al evento `juego_completado` (`eventos`).

La Pregunta del Manual no necesita tablas: usa `preguntas` y `respuestas_preguntas`.

Como toda tabla nueva, con RLS y sin políticas: solo la API (DATABASE_URL) lee y escribe.

Revision ID: 0011
Revises: 0013 (iba sobre 0008; se encadenó después de 0013 al fusionar main para que haya una sola cabeza)
Create Date: 2026-12-12
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0011"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLAS = ("juegos_items", "juegos_respuestas")

CREAR_TABLAS = (
    """
create table public.juegos_items (
  id text primary key,
  juego text not null check (juego in ('que_le_falto','termometro','la_fila')),
  titulo text not null,
  habilidades text[] not null check (cardinality(habilidades) >= 1),
  contenido jsonb not null check (jsonb_typeof(contenido) = 'object'),
  dificultad_b real not null default 0,
  estado text not null default 'borrador' check (estado in ('borrador','aprobado','descartado')),
  actualizado timestamptz not null default now()
)""",
    """
create table public.juegos_respuestas (
  id uuid primary key default gen_random_uuid(),
  servidor_id uuid not null references public.servidores(id) on delete cascade,
  item_id text not null references public.juegos_items(id),
  juego text not null check (juego in ('que_le_falto','termometro','la_fila')),
  momento text check (momento in ('calentamiento','reto','bonus')),
  respuesta jsonb not null check (jsonb_typeof(respuesta) = 'object'),
  aciertos integer not null check (aciertos >= 0),
  total integer not null check (total >= 0),
  creada timestamptz not null default now()
)""",
)

INDICES = (
    "create index juegos_items_juego_estado_idx on public.juegos_items (juego, estado)",
    "create index juegos_respuestas_servidor_creada_idx on public.juegos_respuestas (servidor_id, creada)",
    "create index juegos_respuestas_item_idx on public.juegos_respuestas (item_id)",
)

RLS = tuple(f"alter table public.{t} enable row level security" for t in TABLAS)


def upgrade() -> None:
    for sentencia in (*CREAR_TABLAS, *INDICES, *RLS):
        op.execute(sentencia)


def downgrade() -> None:
    for tabla in reversed(TABLAS):
        op.execute(f"drop table public.{tabla}")

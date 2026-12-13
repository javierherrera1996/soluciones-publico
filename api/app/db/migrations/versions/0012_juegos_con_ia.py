"""Juegos de producir con Claude: conversación con el ciudadano simulado y Tradúcelo claro (HAC-47 a 52).

- `casos.fuentes`: las citas del Manual de cada caso (formato `fuente`), para la retroalimentación del evaluador.
- `conversaciones` y `turnos_conversacion`: cada conversación con el ciudadano simulado, sus turnos y su
  calificación (las tres lecturas del evaluador, la mediana y si quedó incierta).
- `frases_traducelo` e `intentos_traducelo`: las frases de funcionario del juego Tradúcelo claro y cada intento.
- `uso_ia`: los tokens y el costo de cada llamada a Claude, para el tope diario de gasto (HAC-52).

Como toda tabla nueva, con RLS y sin políticas: solo la API (DATABASE_URL) lee y escribe.
Los nombres no chocan con los que la SPEC reserva para el sprint 4 (`sesiones`, `turnos`, `calificaciones`).

Revision ID: 0012
Revises: 0008
Create Date: 2026-12-12
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0012"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# En orden de creación (cada una solo apunta a las de antes); la bajada las borra al revés.
TABLAS = ("conversaciones", "turnos_conversacion", "frases_traducelo", "intentos_traducelo", "uso_ia")

COLUMNAS = ("alter table public.casos add column fuentes jsonb",)

# Cada restricción de tabla va en una sola línea: la prueba que compara modelos y migración lee una columna por línea.
CREAR_TABLAS = (
    """
create table public.conversaciones (
  id uuid primary key default gen_random_uuid(),
  servidor_id uuid not null references public.servidores(id) on delete cascade,
  caso_id text not null references public.casos(id),
  habilidad_id text references public.habilidades(id),
  momento text check (momento in ('calentamiento','reto','bonus')),
  estado text not null default 'abierta' check (estado in ('abierta','calificada')),
  animo smallint not null check (animo between 0 and 100),
  calificacion jsonb,
  creado timestamptz not null default now(),
  cerrado timestamptz,
  constraint conversaciones_calificacion_check check (calificacion is null or jsonb_typeof(calificacion) = 'object')
)""",
    """
create table public.turnos_conversacion (
  id bigint generated always as identity primary key,
  conversacion_id uuid not null references public.conversaciones(id) on delete cascade,
  n smallint not null check (n >= 0),
  autor text not null check (autor in ('ciudadano','servidor')),
  texto text not null check (char_length(texto) between 1 and 2000),
  animo smallint check (animo between 0 and 100),
  creado timestamptz not null default now(),
  constraint turnos_conversacion_conversacion_id_n_key unique (conversacion_id, n)
)""",
    """
create table public.frases_traducelo (
  id text primary key,
  titulo text not null,
  contexto text not null,
  frase_funcionario text not null,
  problemas text[] not null,
  datos_obligatorios text[] not null,
  version_clara text not null,
  tiempo_s smallint not null default 40 check (tiempo_s between 20 and 120),
  habilidades text[] not null,
  dificultad_b real not null default 0,
  fuentes jsonb not null default '[]'::jsonb,
  orden int not null
)""",
    """
create table public.intentos_traducelo (
  id uuid primary key default gen_random_uuid(),
  servidor_id uuid not null references public.servidores(id) on delete cascade,
  frase_id text not null references public.frases_traducelo(id),
  texto text not null check (char_length(texto) between 1 and 2000),
  segundos real,
  momento text check (momento in ('calentamiento','reto','bonus')),
  calificacion jsonb not null,
  creado timestamptz not null default now()
)""",
    """
create table public.uso_ia (
  id bigint generated always as identity primary key,
  perfil_id uuid references public.perfiles(id) on delete set null,
  juego text not null,
  agente text not null,
  modelo text not null,
  tokens_entrada int not null default 0 check (tokens_entrada >= 0),
  tokens_salida int not null default 0 check (tokens_salida >= 0),
  costo_usd real not null default 0 check (costo_usd >= 0),
  creado timestamptz not null default now()
)""",
)

INDICES = (
    "create index conversaciones_servidor_creado_idx on public.conversaciones (servidor_id, creado)",
    "create index intentos_traducelo_servidor_creado_idx on public.intentos_traducelo (servidor_id, creado)",
    "create index uso_ia_creado_idx on public.uso_ia (creado)",
    "create index uso_ia_perfil_creado_idx on public.uso_ia (perfil_id, creado)",
)

RLS = tuple(f"alter table public.{t} enable row level security" for t in TABLAS)


def upgrade() -> None:
    for sentencia in (*COLUMNAS, *CREAR_TABLAS, *INDICES, *RLS):
        op.execute(sentencia)


def downgrade() -> None:
    for tabla in reversed(TABLAS):
        op.execute(f"drop table public.{tabla}")
    op.execute("alter table public.casos drop column fuentes")

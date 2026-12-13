"""Juegos de confianza y pop-up aleatorio (D17, HAC-29): lo que mide la prosocialidad y el efecto de practicar.

- `servidores.pop_up_asignado` es la Z del 2SLS: se sortea una vez por persona (null = aún sin sortear).
- `servidores.sintetico` marca los jugadores sintéticos de la demo, para mostrarlos como tales y poder borrarlos.
- `consentimientos_confianza`: quién aceptó jugar, cuándo y con qué versión del texto.
- `decisiones_confianza`: una fila por persona, ronda y juego. Con el método de estrategia, `decision` trae los dos
  roles (formas en SPEC §4).
- `resultados_confianza`: el emparejamiento asíncrono y las fichas que ganó esa decisión.
- `inicios_practica`: cada inicio de práctica y por dónde empezó (`popup_random` o `boton_normal`); con ellos se
  calcula D, la práctica efectiva acumulada.

Como toda tabla nueva, con RLS y sin políticas: solo la API (DATABASE_URL) lee y escribe.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-12
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLAS = ("consentimientos_confianza", "decisiones_confianza", "resultados_confianza", "inicios_practica")

COLUMNAS_SERVIDORES = (
    "alter table public.servidores add column sintetico boolean not null default false;",
    "alter table public.servidores add column pop_up_asignado boolean;",
    "alter table public.servidores add column pop_up_sorteado timestamptz;",
)

CREAR_TABLAS = (
    """
create table public.consentimientos_confianza (
  servidor_id uuid primary key references public.servidores(id) on delete cascade,
  version text not null,
  aceptado timestamptz not null default now()
)""",
    """
create table public.decisiones_confianza (
  id bigint generated always as identity primary key,
  servidor_id uuid not null references public.servidores(id) on delete cascade,
  ronda text not null check (ronda in ('base','semana4','semana8')),
  juego text not null check (juego in ('dictador','ultimatum','confianza','bienes_publicos')),
  decision jsonb not null check (jsonb_typeof(decision) = 'object'),
  sintetico boolean not null default false,
  creado timestamptz not null default now(),
  constraint decisiones_confianza_servidor_id_ronda_juego_key unique (servidor_id, ronda, juego)
)""",
    """
create table public.resultados_confianza (
  id bigint generated always as identity primary key,
  decision_id bigint not null unique references public.decisiones_confianza(id) on delete cascade,
  contrapartes jsonb not null default '[]'::jsonb check (jsonb_typeof(contrapartes) = 'array'),
  fichas integer not null check (fichas >= 0),
  detalle jsonb not null default '{}'::jsonb,
  creado timestamptz not null default now()
)""",
    """
create table public.inicios_practica (
  id bigint generated always as identity primary key,
  servidor_id uuid not null references public.servidores(id) on delete cascade,
  origen text not null check (origen in ('popup_random','boton_normal')),
  creado timestamptz not null default now()
)""",
)

INDICES = (
    "create index decisiones_confianza_ronda_juego_idx on public.decisiones_confianza (ronda, juego)",
    "create index inicios_practica_servidor_creado_idx on public.inicios_practica (servidor_id, creado)",
)

RLS = tuple(f"alter table public.{t} enable row level security" for t in TABLAS)


def upgrade() -> None:
    for sentencia in (*COLUMNAS_SERVIDORES, *CREAR_TABLAS, *INDICES, *RLS):
        op.execute(sentencia)


def downgrade() -> None:
    for tabla in reversed(TABLAS):
        op.execute(f"drop table public.{tabla}")
    op.execute("alter table public.servidores drop column pop_up_sorteado;")
    op.execute("alter table public.servidores drop column pop_up_asignado;")
    op.execute("alter table public.servidores drop column sintetico;")

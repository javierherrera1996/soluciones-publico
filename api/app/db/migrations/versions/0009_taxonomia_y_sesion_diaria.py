"""Taxonomía en dos ejes y sesión diaria (agente T): el grupo sale de la habilidad, el plan del día y LinUCB.

- `preguntas`: el grupo ya no se escribe a mano. Un disparador lo copia de `habilidades.dimension` cada vez que
  una pregunta entra o cambia de habilidad, y otro lo actualiza si una habilidad cambia de dimensión. Una pregunta
  aprobada lleva siempre su habilidad (`preguntas_aprobada_con_habilidad_check`). En Supabase la tabla estaba
  vacía; en una base local, las aprobadas sin habilidad vuelven a borrador antes de crear la regla.
- `planes_sesion`: el plan de cada persona para cada día (calentamiento, reto y bonus), con el contexto que vio
  LinUCB, el P(L) de antes y, cuando el momento se hace, la recompensa (cuánto subió P(L)).
- `linucb_brazos`: el estado de LinUCB por momento y juego (A⁻¹ y b en JSON). Es de toda la app: lo personal
  entra por el contexto.

Como toda tabla nueva, con RLS y sin políticas: solo la API (DATABASE_URL) lee y escribe.

Revision ID: 0009
Revises: 0012
Create Date: 2026-12-12
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0009"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLAS = ("planes_sesion", "linucb_brazos")
MOMENTOS = "('calentamiento','reto','bonus')"
JUEGOS = "('pregunta_manual','que_le_falto','la_fila','termometro','conversacion','traducelo_claro')"

PREGUNTAS = (
    # Lo que ya hubiera en una base local queda con el grupo de su habilidad.
    "update public.preguntas p set grupo = h.dimension from public.habilidades h"
    " where p.habilidad_id = h.id and p.grupo <> h.dimension;",
    "update public.preguntas set estado = 'borrador' where estado = 'aprobada' and habilidad_id is null;",
    "alter table public.preguntas add constraint preguntas_aprobada_con_habilidad_check"
    " check (estado <> 'aprobada' or habilidad_id is not null);",
    """
create function public.grupo_de_la_habilidad() returns trigger
language plpgsql set search_path = public as $$
declare d text;
begin
  if new.habilidad_id is not null then
    select h.dimension into d from public.habilidades h where h.id = new.habilidad_id;
    if found then
      new.grupo := d;  -- si la habilidad no existe, la llave foránea rechaza la fila
    end if;
  end if;
  return new;
end $$""",
    "create trigger preguntas_grupo_de_la_habilidad before insert or update of habilidad_id, grupo"
    " on public.preguntas for each row execute function public.grupo_de_la_habilidad();",
    """
create function public.grupo_por_dimension() returns trigger
language plpgsql set search_path = public as $$
begin
  update public.preguntas set grupo = new.dimension where habilidad_id = new.id and grupo <> new.dimension;
  return new;
end $$""",
    "create trigger habilidades_dimension_a_preguntas after update of dimension"
    " on public.habilidades for each row execute function public.grupo_por_dimension();",
)

# Las funciones solo corren como disparadores: nadie las llama por la API de datos.
QUITAR_PERMISOS = """
do $$
declare f text;
begin
  foreach f in array array['public.grupo_de_la_habilidad()', 'public.grupo_por_dimension()'] loop
    execute format('revoke execute on function %s from public', f);
    if exists (select 1 from pg_roles where rolname = 'anon') then
      execute format('revoke execute on function %s from anon', f);
    end if;
    if exists (select 1 from pg_roles where rolname = 'authenticated') then
      execute format('revoke execute on function %s from authenticated', f);
    end if;
  end loop;
end
$$"""

CREAR_TABLAS = (
    f"""
create table public.planes_sesion (
  id bigint generated always as identity primary key,
  servidor_id uuid not null references public.servidores(id) on delete cascade,
  fecha date not null,
  momento text not null check (momento in {MOMENTOS}),
  juego text not null check (juego in {JUEGOS}),
  habilidad_id text not null references public.habilidades(id),
  motivo text not null check (motivo in ('repaso','mas_debil')),
  contexto jsonb not null check (jsonb_typeof(contexto) = 'array'),
  p_antes real not null check (p_antes between 0 and 1),
  hecho timestamptz,
  recompensa real,
  creado timestamptz not null default now(),
  constraint planes_sesion_servidor_id_fecha_momento_key unique (servidor_id, fecha, momento)
)""",
    f"""
create table public.linucb_brazos (
  momento text not null check (momento in {MOMENTOS}),
  juego text not null check (juego in {JUEGOS}),
  a_inv jsonb not null check (jsonb_typeof(a_inv) = 'array'),
  b jsonb not null check (jsonb_typeof(b) = 'array'),
  n int not null default 0 check (n >= 0),
  actualizado timestamptz not null default now(),
  primary key (momento, juego)
)""",
)

RLS = tuple(f"alter table public.{t} enable row level security" for t in TABLAS)


def upgrade() -> None:
    for sentencia in (*PREGUNTAS, QUITAR_PERMISOS, *CREAR_TABLAS, *RLS):
        op.execute(sentencia)


def downgrade() -> None:
    for tabla in reversed(TABLAS):
        op.execute(f"drop table public.{tabla}")
    op.execute("drop trigger habilidades_dimension_a_preguntas on public.habilidades;")
    op.execute("drop function public.grupo_por_dimension();")
    op.execute("drop trigger preguntas_grupo_de_la_habilidad on public.preguntas;")
    op.execute("drop function public.grupo_de_la_habilidad();")
    op.execute("alter table public.preguntas drop constraint preguntas_aprobada_con_habilidad_check;")

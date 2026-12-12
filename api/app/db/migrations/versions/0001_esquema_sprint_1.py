"""Esquema del sprint 1: tablas, RLS y disparador crear_perfil (SPEC §4 y §14).

Cambio de contrato acordado frente al SPEC: `casos` lleva `canal` (ventanilla, telefono o digital).

La llave foránea de `perfiles` a `auth.users`, la función `crear_perfil()` y el disparador
`al_crear_usuario` solo se crean si existe el esquema `auth` (Supabase). En un Postgres local no
existe y la migración los omite.

Revision ID: 0001
Revises:
Create Date: 2026-12-12
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLAS = ("entidades", "servidores", "perfiles", "admins_iniciales", "habilidades", "casos", "respuestas", "juego")

EXTENSIONES = (
    "create extension if not exists vector",
    "create extension if not exists pgcrypto",  # gen_random_uuid()
)

CREAR_TABLAS = (
    """
create table public.entidades (
  id uuid primary key default gen_random_uuid(),
  nombre text not null
)""",
    """
create table public.servidores (
  id uuid primary key default gen_random_uuid(),
  entidad_id uuid references public.entidades(id),
  alias text not null,
  canal text check (canal in ('ventanilla','telefono','digital')),
  hora_aviso time,
  autorizacion_fecha timestamptz,
  creado timestamptz not null default now()
)""",
    # La llave foránea a auth.users se agrega abajo, solo si existe el esquema auth.
    """
create table public.perfiles (
  id uuid primary key,
  correo text not null unique,
  nombre text,
  rol text not null default 'usuario' check (rol in ('admin','usuario')),
  proveedor text,
  es_demo boolean not null default false,
  servidor_id uuid unique references public.servidores(id),
  creado timestamptz not null default now()
)""",
    """
create table public.admins_iniciales (
  correo text primary key
)""",
    """
create table public.habilidades (
  id text primary key,
  nombre text not null,
  criterios jsonb not null
)""",
    """
create table public.casos (
  id text primary key,
  titulo text not null,
  habilidades text[] not null,
  enunciado text not null,
  canal text not null check (canal in ('ventanilla','telefono','digital')),
  respuesta_modelo text not null,
  perfil jsonb,
  dificultad_b real not null default 0,
  orden int not null
)""",
    """
create table public.respuestas (
  id uuid primary key default gen_random_uuid(),
  servidor_id uuid not null references public.servidores(id),
  caso_id text not null references public.casos(id),
  texto text not null,
  autoevaluacion jsonb,
  creado timestamptz not null default now()
)""",
    """
create table public.juego (
  servidor_id uuid primary key references public.servidores(id),
  racha int not null default 0,
  ultima_practica date,
  xp_total int not null default 0,
  xp_semana int not null default 0
)""",
)

# RLS en todas las tablas de public, sin políticas: la llave pública no lee nada.
# Solo la API, con su conexión de servidor (DATABASE_URL), accede a los datos.
# alembic_version también vive en public, así que también se cierra.
RLS = tuple(f"alter table public.{t} enable row level security" for t in (*TABLAS, "alembic_version"))

# Perfil al primer ingreso (SPEC §14, paso 6). Sirve igual para Google, Microsoft (azure) y para las
# cuentas demo creadas con correo y clave (proveedor 'email', sin nombre en los metadatos: alias 'Servidor').
# Cambios frente al SPEC: el correo de admins_iniciales se compara sin mayúsculas y el nombre usa
# 'name' cuando el proveedor no manda 'full_name'.
DISPARADOR = """
do $$
begin
  if exists (select 1 from information_schema.schemata where schema_name = 'auth') then
    alter table public.perfiles
      add constraint perfiles_id_fkey foreign key (id) references auth.users(id) on delete cascade;

    create or replace function public.crear_perfil() returns trigger
    language plpgsql security definer set search_path = public as $fn$
    declare
      v_nombre text;
      v_proveedor text;
      s_id uuid;
    begin
      v_nombre := nullif(trim(coalesce(new.raw_user_meta_data->>'full_name', new.raw_user_meta_data->>'name')), '');
      v_proveedor := new.raw_app_meta_data->>'provider';
      if exists (select 1 from public.admins_iniciales a where lower(a.correo) = lower(new.email)) then
        insert into public.perfiles (id, correo, nombre, rol, proveedor)
        values (new.id, new.email, v_nombre, 'admin', v_proveedor);
      else
        insert into public.servidores (alias)
        values (coalesce(nullif(split_part(v_nombre, ' ', 1), ''), 'Servidor'))
        returning id into s_id;
        insert into public.juego (servidor_id) values (s_id);
        insert into public.perfiles (id, correo, nombre, rol, proveedor, servidor_id)
        values (new.id, new.email, v_nombre, 'usuario', v_proveedor, s_id);
      end if;
      return new;
    end
    $fn$;

    drop trigger if exists al_crear_usuario on auth.users;
    create trigger al_crear_usuario after insert on auth.users
      for each row execute function public.crear_perfil();
  end if;
end
$$"""

QUITAR_DISPARADOR = """
do $$
begin
  if exists (select 1 from information_schema.schemata where schema_name = 'auth') then
    drop trigger if exists al_crear_usuario on auth.users;
  end if;
end
$$"""


def upgrade() -> None:
    for sentencia in (*EXTENSIONES, *CREAR_TABLAS, *RLS, DISPARADOR):
        op.execute(sentencia)


def downgrade() -> None:
    op.execute(QUITAR_DISPARADOR)
    op.execute("drop function if exists public.crear_perfil()")
    for tabla in ("respuestas", "juego", "perfiles", "casos", "habilidades", "admins_iniciales", "servidores", "entidades"):
        op.execute(f"drop table public.{tabla}")
    # Las extensiones se quedan: vector ya venía activa en Supabase y otras cosas pueden usarlas.

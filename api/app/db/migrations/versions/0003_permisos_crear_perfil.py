"""Quita el permiso de ejecutar crear_perfil() a las llaves públicas (alerta del Security Advisor de Supabase).

La función solo corre como disparador de auth.users; nadie debe poder llamarla por la API de datos.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

QUITAR = """
do $$
begin
  if exists (select 1 from pg_proc where proname = 'crear_perfil' and pronamespace = 'public'::regnamespace) then
    revoke execute on function public.crear_perfil() from public;
    if exists (select 1 from pg_roles where rolname = 'anon') then
      revoke execute on function public.crear_perfil() from anon;
    end if;
    if exists (select 1 from pg_roles where rolname = 'authenticated') then
      revoke execute on function public.crear_perfil() from authenticated;
    end if;
    if exists (select 1 from pg_roles where rolname = 'supabase_auth_admin') then
      grant execute on function public.crear_perfil() to supabase_auth_admin;
    end if;
  end if;
end
$$"""

DEVOLVER = """
do $$
begin
  if exists (select 1 from pg_proc where proname = 'crear_perfil' and pronamespace = 'public'::regnamespace) then
    grant execute on function public.crear_perfil() to public;
  end if;
end
$$"""


def upgrade() -> None:
    op.execute(QUITAR)


def downgrade() -> None:
    op.execute(DEVOLVER)

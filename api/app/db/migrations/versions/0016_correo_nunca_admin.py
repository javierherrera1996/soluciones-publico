"""Una cuenta creada con correo y contraseña nunca nace admin.

El disparador `crear_perfil` (0001) da rol admin a quien entre con un correo de `admins_iniciales`. Con Google o
Microsoft eso es seguro: el proveedor ya verificó que el correo es de esa persona. Con correo y contraseña
(proveedor `email`) no siempre: si se apaga la confirmación por correo, cualquiera podría registrarse con el correo
de un admin que todavía no ha entrado y quedar como admin. Desde esta migración, una cuenta con proveedor `email`
siempre nace `usuario` (con su servidor y su juego). Nada más cambia: los admins siguen entrando con Google y las
cuentas demo reciben su rol de `scripts/crear_demo.py`, que lo fija después de crearlas.

`create or replace` conserva el dueño y los permisos de la función (0003). No toca el disparador ni los datos.

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-13
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ES_ADMIN_ANTES = "exists (select 1 from public.admins_iniciales a where lower(a.correo) = lower(new.email))"
ES_ADMIN_AHORA = f"coalesce(v_proveedor, '') <> 'email' and {ES_ADMIN_ANTES}"

FUNCION = """
do $$
begin
  if exists (select 1 from information_schema.schemata where schema_name = 'auth') then
    create or replace function public.crear_perfil() returns trigger
    language plpgsql security definer set search_path = public as $fn$
    declare
      v_nombre text;
      v_proveedor text;
      s_id uuid;
    begin
      v_nombre := nullif(trim(coalesce(new.raw_user_meta_data->>'full_name', new.raw_user_meta_data->>'name')), '');
      v_proveedor := new.raw_app_meta_data->>'provider';
      if {es_admin} then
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
  end if;
end
$$"""


def upgrade() -> None:
    op.execute(FUNCION.replace("{es_admin}", ES_ADMIN_AHORA))


def downgrade() -> None:
    op.execute(FUNCION.replace("{es_admin}", ES_ADMIN_ANTES))

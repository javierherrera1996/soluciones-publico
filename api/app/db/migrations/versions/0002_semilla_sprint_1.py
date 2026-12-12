"""Semilla del sprint 1: entidades y habilidades (SPEC §4).

`admins_iniciales` queda vacía a propósito: los correos reales nunca van al repositorio y se agregan
a mano en Supabase. Los casos se cargan con `api/scripts/cargar_contenido.py`.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-12
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ENTIDADES = (
    "Secretaría General",
    "Secretaría de Movilidad",
    "Secretaría de Hacienda",
    "Secretaría de Salud",
    "Secretaría de Educación",
)

HABILIDADES = (
    ("empatia", "Empatía"),
    ("lenguaje_claro", "Lenguaje claro"),
    ("manejo_conflicto", "Manejo de conflicto"),
    ("gestion_peticiones", "Gestión de peticiones"),
)

CRITERIOS = '["empatia","claridad","solucion","plazo"]'


def _lista(valores: Sequence[str]) -> str:
    return ", ".join(f"'{v}'" for v in valores)


def upgrade() -> None:
    filas = ", ".join(f"('{nombre}')" for nombre in ENTIDADES)
    op.execute(
        f"""
insert into public.entidades (nombre)
select v.nombre from (values {filas}) as v(nombre)
where not exists (select 1 from public.entidades e where e.nombre = v.nombre)"""
    )
    filas = ", ".join(f"('{id_}', '{nombre}', '{CRITERIOS}'::jsonb)" for id_, nombre in HABILIDADES)
    op.execute(f"insert into public.habilidades (id, nombre, criterios) values {filas} on conflict (id) do nothing")


def downgrade() -> None:
    op.execute(f"delete from public.habilidades where id in ({_lista([h for h, _ in HABILIDADES])})")
    op.execute(
        f"""
delete from public.entidades
where nombre in ({_lista(ENTIDADES)})
  and id not in (select entidad_id from public.servidores where entidad_id is not null)"""
    )

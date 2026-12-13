"""Tres dimensiones y diez habilidades (eje «qué entrena» del motor).

Cada habilidad pertenece a una sola dimensión: técnica, socioemocional o estratégica (las tres de la hoja del reto).
Las cuatro habilidades del sprint 1 quedan como estaban y reciben su dimensión; se agregan seis.
`criterios` dice qué criterios de la rúbrica de los casos cuentan como evidencia de cada habilidad.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-12
"""

import json
from collections.abc import Sequence

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DIMENSIONES = ("tecnica", "socioemocional", "estrategica")

# Las del sprint 1 (0002): solo cambia la dimensión.
DIMENSION_DE = {
    "lenguaje_claro": "tecnica",
    "gestion_peticiones": "tecnica",
    "empatia": "socioemocional",
    "manejo_conflicto": "socioemocional",
}

NUEVAS = (
    ("protocolos_atencion", "Protocolos de atención", "tecnica", ["solucion"]),
    ("atencion_diferencial", "Atención diferencial", "tecnica", ["empatia", "solucion"]),
    ("autocuidado", "Autocuidado", "socioemocional", []),
    ("orientacion_ciudadania", "Orientación a la ciudadanía", "estrategica", ["solucion"]),
    ("trabajo_equipo", "Trabajo en equipo", "estrategica", []),
    ("adaptacion_aprendizaje", "Adaptación al cambio y aprendizaje continuo", "estrategica", []),
)


def upgrade() -> None:
    op.execute("alter table public.habilidades add column dimension text;")
    for habilidad, dimension in DIMENSION_DE.items():
        op.execute(f"update public.habilidades set dimension = '{dimension}' where id = '{habilidad}';")
    filas = ", ".join(f"('{i}', '{n}', '{d}', '{json.dumps(c)}'::jsonb)" for i, n, d, c in NUEVAS)
    op.execute(
        f"insert into public.habilidades (id, nombre, dimension, criterios) values {filas} on conflict (id) do nothing;"
    )
    op.execute("alter table public.habilidades alter column dimension set not null;")
    op.execute(
        "alter table public.habilidades add constraint habilidades_dimension_check check "
        "(dimension in ('tecnica','socioemocional','estrategica'));"
    )


def downgrade() -> None:
    ids = ", ".join(f"'{i}'" for i, *_ in NUEVAS)
    op.execute(f"delete from public.habilidades where id in ({ids});")
    op.execute("alter table public.habilidades drop constraint habilidades_dimension_check;")
    op.execute("alter table public.habilidades drop column dimension;")

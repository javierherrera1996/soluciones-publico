"""Sprint 3: banco de preguntas, documentos para la IA, motor, eventos y notificaciones (SPEC §4).

- `documentos`: textos que sube un admin para que la IA proponga preguntas.
- `preguntas`: el banco (semillas de los cursos, escritas a mano o propuestas por la IA). Las que propone la
  IA nacen en borrador; una pregunta solo se aprueba con la cita verificada.
- `respuestas_preguntas`: cada respuesta de un usuario a una pregunta.
- `dominio`: BKT (`p_dominio`) y Elo de la persona (`theta`) por servidor y habilidad (SPEC §8).
- `eventos`: registro de uso para los indicadores oficiales (uso activo mensual, recordación, etc.).
- `notificaciones`, `suscripciones_push` y `preferencias_notificacion`: avisos en la app y push.

Como toda tabla nueva, con RLS y sin políticas: solo la API (DATABASE_URL) lee y escribe.
Las llaves a `perfiles` que guardan quién hizo algo quedan en null si se borra el perfil; las que son del
propio perfil (avisos, suscripciones y preferencias) se borran con él.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-12
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# En orden de creación (cada una solo apunta a las de antes); la bajada las borra al revés.
TABLAS = (
    "documentos",
    "preguntas",
    "respuestas_preguntas",
    "dominio",
    "eventos",
    "notificaciones",
    "suscripciones_push",
    "preferencias_notificacion",
)

# Cada restricción de tabla va en una sola línea: la prueba que compara modelos y migración lee una columna por línea.
CREAR_TABLAS = (
    """
create table public.documentos (
  id uuid primary key default gen_random_uuid(),
  titulo text not null check (char_length(titulo) between 1 and 200),
  texto text not null check (char_length(texto) between 1 and 200000),
  estado text not null default 'listo' check (estado in ('procesando','listo','error')),
  error text,
  preguntas_generadas int not null default 0 check (preguntas_generadas >= 0),
  subido_por uuid references public.perfiles(id) on delete set null,
  creado timestamptz not null default now()
)""",
    """
create table public.preguntas (
  id text primary key,
  tipo text not null check (tipo in ('opcion_multiple','verdadero_falso')),
  enunciado text not null,
  opciones jsonb not null,
  correcta smallint not null,
  explicacion text not null,
  fuentes jsonb not null,
  estado text not null default 'borrador' check (estado in ('borrador','aprobada','descartada')),
  origen text not null check (origen in ('semilla','manual','ia')),
  grupo text not null check (grupo in ('tecnica','socioemocional','estrategica')),
  habilidad_id text references public.habilidades(id),
  curso text,
  documento_id uuid references public.documentos(id) on delete set null,
  cita_verificada boolean not null default false,
  dificultad_b real not null default 0,
  creada_por uuid references public.perfiles(id) on delete set null,
  revisada_por uuid references public.perfiles(id) on delete set null,
  creada timestamptz not null default now(),
  actualizada timestamptz not null default now(),
  constraint preguntas_opciones_check check (case when jsonb_typeof(opciones) = 'array' then (tipo = 'verdadero_falso' and jsonb_array_length(opciones) = 2) or (tipo = 'opcion_multiple' and jsonb_array_length(opciones) between 4 and 5) else false end),
  constraint preguntas_correcta_check check (correcta >= 0 and correcta < (case when jsonb_typeof(opciones) = 'array' then jsonb_array_length(opciones) else 0 end)),
  constraint preguntas_fuentes_check check (case when jsonb_typeof(fuentes) = 'array' then jsonb_array_length(fuentes) >= 1 else false end),
  constraint preguntas_aprobada_con_cita_check check (estado <> 'aprobada' or cita_verificada)
)""",
    """
create table public.respuestas_preguntas (
  id uuid primary key default gen_random_uuid(),
  servidor_id uuid not null references public.servidores(id),
  pregunta_id text not null references public.preguntas(id),
  elegida smallint not null check (elegida between 0 and 4),
  correcta boolean not null,
  creada timestamptz not null default now()
)""",
    """
create table public.dominio (
  servidor_id uuid not null references public.servidores(id),
  habilidad_id text not null references public.habilidades(id),
  p_dominio real not null default 0.30 check (p_dominio between 0 and 1),
  theta real not null default 0,
  intentos int not null default 0 check (intentos >= 0),
  dominada_en timestamptz,
  actualizado timestamptz not null default now(),
  primary key (servidor_id, habilidad_id)
)""",
    """
create table public.eventos (
  id bigint generated always as identity primary key,
  perfil_id uuid references public.perfiles(id) on delete set null,
  tipo text not null,
  datos jsonb not null default '{}'::jsonb,
  creado timestamptz not null default now()
)""",
    """
create table public.notificaciones (
  id uuid primary key default gen_random_uuid(),
  perfil_id uuid not null references public.perfiles(id) on delete cascade,
  tipo text not null check (tipo in ('recordatorio','racha_en_riesgo','repaso','preguntas_nuevas','rol_cambiado','sistema')),
  titulo text not null,
  cuerpo text not null,
  url text check (url ~ '^/([^/\\\\]|$)'),
  leida_en timestamptz,
  creada timestamptz not null default now()
)""",
    """
create table public.suscripciones_push (
  id uuid primary key default gen_random_uuid(),
  perfil_id uuid not null references public.perfiles(id) on delete cascade,
  endpoint text not null unique,
  p256dh text not null,
  auth text not null,
  user_agent text,
  creada timestamptz not null default now()
)""",
    """
create table public.preferencias_notificacion (
  perfil_id uuid primary key references public.perfiles(id) on delete cascade,
  recordatorio_activo boolean not null default true,
  hora_recordatorio smallint check (hora_recordatorio between 0 and 23),
  push_activo boolean not null default false,
  actualizado timestamptz not null default now()
)""",
)

INDICES = (
    # Selector: aprobadas de una habilidad; revisión del admin: por estado.
    "create index preguntas_estado_habilidad_idx on public.preguntas (estado, habilidad_id)",
    "create index preguntas_documento_idx on public.preguntas (documento_id)",
    "create index preguntas_curso_idx on public.preguntas (curso)",
    # Qué respondió cada persona y cuándo (no repetir en 7 días, repaso a 1, 3 y 7 días).
    "create index respuestas_preguntas_servidor_creada_idx on public.respuestas_preguntas (servidor_id, creada)",
    "create index respuestas_preguntas_pregunta_idx on public.respuestas_preguntas (pregunta_id)",
    # Indicadores: por tipo y fecha; uso activo mensual: personas distintas por mes.
    "create index eventos_tipo_creado_idx on public.eventos (tipo, creado)",
    "create index eventos_perfil_creado_idx on public.eventos (perfil_id, creado)",
    # La campana: las más recientes de la persona y las que no ha leído.
    "create index notificaciones_perfil_creada_idx on public.notificaciones (perfil_id, creada desc)",
    "create index notificaciones_sin_leer_idx on public.notificaciones (perfil_id) where leida_en is null",
    "create index suscripciones_push_perfil_idx on public.suscripciones_push (perfil_id)",
)

RLS = tuple(f"alter table public.{t} enable row level security" for t in TABLAS)


def upgrade() -> None:
    for sentencia in (*CREAR_TABLAS, *INDICES, *RLS):
        op.execute(sentencia)


def downgrade() -> None:
    # Los índices se van con sus tablas.
    for tabla in reversed(TABLAS):
        op.execute(f"drop table public.{tabla}")

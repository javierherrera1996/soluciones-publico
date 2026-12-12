"""Modelos SQLAlchemy 2 de las tablas (SPEC §4).

Reflejan las migraciones (0001 y 0004 para el sprint 1, 0005 para el sprint 3); si cambia una tabla, se
cambia aquí y se agrega una migración nueva.
`auth.users` es de Supabase y no se modela: `Perfil.id` es el mismo id del usuario de Supabase
(el `sub` del token), y la llave foránea hacia `auth.users` solo existe en Supabase.
"""

import uuid
from datetime import date, datetime, time
from typing import Any

from sqlalchemy import (
    REAL,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    SmallInteger,
    Text,
    Time,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

ROLES = ("admin", "usuario")
CANALES = ("ventanilla", "telefono", "digital")
TIPOS_PREGUNTA = ("opcion_multiple", "verdadero_falso")
ESTADOS_PREGUNTA = ("borrador", "aprobada", "descartada")
ORIGENES_PREGUNTA = ("semilla", "manual", "ia")
GRUPOS = ("tecnica", "socioemocional", "estrategica")
ESTADOS_DOCUMENTO = ("procesando", "listo", "error")
TIPOS_NOTIFICACION = ("recordatorio", "racha_en_riesgo", "repaso", "preguntas_nuevas", "rol_cambiado", "sistema")
P_L0 = 0.30  # BKT: P(L0), SPEC §8.1


def _en(columna: str, valores: tuple[str, ...]) -> str:
    return f"{columna} in ({', '.join(repr(v) for v in valores)})"


def _id_uuid() -> Mapped[uuid.UUID]:
    return mapped_column(Uuid, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))


def _creado() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


def _perfil_que_hizo() -> Mapped[uuid.UUID | None]:
    """Quién subió, creó o revisó algo: queda en null si se borra el perfil."""
    return mapped_column(ForeignKey("perfiles.id", ondelete="SET NULL"))


def _perfil_dueno() -> Mapped[uuid.UUID]:
    """El perfil dueño de la fila: si se borra el perfil, la fila se va con él."""
    return mapped_column(ForeignKey("perfiles.id", ondelete="CASCADE"), nullable=False)


def _bool(defecto: bool) -> Mapped[bool]:
    return mapped_column(Boolean, nullable=False, default=defecto, server_default=text(str(defecto).lower()))


def _entero(tipo=Integer, defecto: int = 0) -> Mapped[int]:
    return mapped_column(tipo, nullable=False, default=defecto, server_default=text(str(defecto)))


class Base(DeclarativeBase):
    pass


class Entidad(Base):
    __tablename__ = "entidades"

    id: Mapped[uuid.UUID] = _id_uuid()
    nombre: Mapped[str] = mapped_column(Text, nullable=False)


class Servidor(Base):
    """La persona que practica (rol usuario). Su perfil apunta aquí con `servidor_id`."""

    __tablename__ = "servidores"
    __table_args__ = (CheckConstraint(_en("canal", CANALES), name="servidores_canal_check"),)

    id: Mapped[uuid.UUID] = _id_uuid()
    entidad_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("entidades.id"))
    alias: Mapped[str] = mapped_column(Text, nullable=False)
    canal: Mapped[str | None] = mapped_column(Text)
    hora_aviso: Mapped[time | None] = mapped_column(Time)
    autorizacion_fecha: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    creado: Mapped[datetime] = _creado()

    entidad: Mapped[Entidad | None] = relationship()


class Perfil(Base):
    """Quien entra (SPEC §14). Lo crea el disparador `crear_perfil` al primer ingreso."""

    __tablename__ = "perfiles"
    __table_args__ = (CheckConstraint(_en("rol", ROLES), name="perfiles_rol_check"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)  # = auth.users.id
    correo: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    nombre: Mapped[str | None] = mapped_column(Text)
    rol: Mapped[str] = mapped_column(Text, nullable=False, default="usuario", server_default="usuario")
    proveedor: Mapped[str | None] = mapped_column(Text)  # 'google', 'azure' o 'email' (cuentas demo)
    es_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    servidor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("servidores.id"), unique=True)
    creado: Mapped[datetime] = _creado()

    servidor: Mapped[Servidor | None] = relationship()


class AdminInicial(Base):
    """Quien entra con uno de estos correos queda como admin. Los correos reales no van al repositorio."""

    __tablename__ = "admins_iniciales"

    correo: Mapped[str] = mapped_column(Text, primary_key=True)


class Habilidad(Base):
    __tablename__ = "habilidades"

    id: Mapped[str] = mapped_column(Text, primary_key=True)  # 'empatia', 'lenguaje_claro', ...
    nombre: Mapped[str] = mapped_column(Text, nullable=False)
    criterios: Mapped[list[str]] = mapped_column(JSONB, nullable=False)


class Caso(Base):
    """Un caso de `contenido/casos/` (formato `caso_contenido`). La API no entrega `respuesta_modelo` antes de responder."""

    __tablename__ = "casos"
    __table_args__ = (CheckConstraint(_en("canal", CANALES), name="casos_canal_check"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True)  # 'caso-ventanilla-prisa'
    titulo: Mapped[str] = mapped_column(Text, nullable=False)
    habilidades: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    enunciado: Mapped[str] = mapped_column(Text, nullable=False)
    canal: Mapped[str] = mapped_column(Text, nullable=False)
    respuesta_modelo: Mapped[str] = mapped_column(Text, nullable=False)
    perfil: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    dificultad_b: Mapped[float] = mapped_column(REAL, nullable=False, default=0.0, server_default=text("0"))
    orden: Mapped[int] = mapped_column(Integer, nullable=False)


class Respuesta(Base):
    __tablename__ = "respuestas"

    id: Mapped[uuid.UUID] = _id_uuid()
    servidor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("servidores.id"), nullable=False)
    caso_id: Mapped[str] = mapped_column(ForeignKey("casos.id"), nullable=False)
    texto: Mapped[str] = mapped_column(Text, nullable=False)
    autoevaluacion: Mapped[dict[str, float] | None] = mapped_column(JSONB)  # {"empatia":1,"claridad":0.5,...}
    creado: Mapped[datetime] = _creado()

    caso: Mapped[Caso] = relationship()


class Juego(Base):
    """Racha y XP de un servidor (SPEC §7). Se crea junto con el servidor."""

    __tablename__ = "juego"

    servidor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("servidores.id"), primary_key=True)
    racha: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    ultima_practica: Mapped[date | None] = mapped_column(Date)
    xp_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    xp_semana: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))


class Rubrica(Base):
    """La rúbrica de `contenido/rubrica.json` (formato `rubrica`), cargada con `api/scripts/cargar_contenido.py`.

    La API corre en Vercel con raíz `api/` y no lee `contenido/`: la rúbrica vive aquí, con id 'principal'.
    Tabla de la migración 0004."""

    __tablename__ = "rubricas"

    id: Mapped[str] = mapped_column(Text, primary_key=True)  # 'principal'
    criterios: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    actualizado: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


# --- Sprint 3 (migración 0005) -------------------------------------------------------------


class Documento(Base):
    """Un texto que subió un admin para que la IA proponga preguntas (`nuevo_documento`, `documento`)."""

    __tablename__ = "documentos"
    __table_args__ = (
        CheckConstraint("char_length(titulo) between 1 and 200", name="documentos_titulo_check"),
        CheckConstraint("char_length(texto) between 1 and 200000", name="documentos_texto_check"),
        CheckConstraint(_en("estado", ESTADOS_DOCUMENTO), name="documentos_estado_check"),
        CheckConstraint("preguntas_generadas >= 0", name="documentos_preguntas_generadas_check"),
    )

    id: Mapped[uuid.UUID] = _id_uuid()
    titulo: Mapped[str] = mapped_column(Text, nullable=False)
    texto: Mapped[str] = mapped_column(Text, nullable=False)
    estado: Mapped[str] = mapped_column(Text, nullable=False, default="listo", server_default="listo")
    error: Mapped[str | None] = mapped_column(Text)
    preguntas_generadas: Mapped[int] = _entero()
    subido_por: Mapped[uuid.UUID | None] = _perfil_que_hizo()
    creado: Mapped[datetime] = _creado()


class Pregunta(Base):
    """Una pregunta del banco (`pregunta_admin`). Al usuario solo llegan las aprobadas, sin la correcta (`pregunta`).

    Una pregunta se aprueba solo con `cita_verificada` (la calcula la API); las de la IA nacen en borrador."""

    __tablename__ = "preguntas"
    __table_args__ = (
        CheckConstraint(_en("tipo", TIPOS_PREGUNTA), name="preguntas_tipo_check"),
        CheckConstraint(_en("estado", ESTADOS_PREGUNTA), name="preguntas_estado_check"),
        CheckConstraint(_en("origen", ORIGENES_PREGUNTA), name="preguntas_origen_check"),
        CheckConstraint(_en("grupo", GRUPOS), name="preguntas_grupo_check"),
        CheckConstraint(
            "case when jsonb_typeof(opciones) = 'array' then"
            " (tipo = 'verdadero_falso' and jsonb_array_length(opciones) = 2)"
            " or (tipo = 'opcion_multiple' and jsonb_array_length(opciones) between 4 and 5)"
            " else false end",
            name="preguntas_opciones_check",
        ),
        CheckConstraint(
            "correcta >= 0 and correcta <"
            " (case when jsonb_typeof(opciones) = 'array' then jsonb_array_length(opciones) else 0 end)",
            name="preguntas_correcta_check",
        ),
        CheckConstraint(
            "case when jsonb_typeof(fuentes) = 'array' then jsonb_array_length(fuentes) >= 1 else false end",
            name="preguntas_fuentes_check",
        ),
        CheckConstraint("estado <> 'aprobada' or cita_verificada", name="preguntas_aprobada_con_cita_check"),
        Index("preguntas_estado_habilidad_idx", "estado", "habilidad_id"),
        Index("preguntas_documento_idx", "documento_id"),
        Index("preguntas_curso_idx", "curso"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)  # 'alterado-p1' en las semillas
    tipo: Mapped[str] = mapped_column(Text, nullable=False)
    enunciado: Mapped[str] = mapped_column(Text, nullable=False)
    opciones: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    correcta: Mapped[int] = mapped_column(SmallInteger, nullable=False)  # índice en opciones, desde 0
    explicacion: Mapped[str] = mapped_column(Text, nullable=False)
    fuentes: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)  # formato `fuente`
    estado: Mapped[str] = mapped_column(Text, nullable=False, default="borrador", server_default="borrador")
    origen: Mapped[str] = mapped_column(Text, nullable=False)
    grupo: Mapped[str] = mapped_column(Text, nullable=False)
    habilidad_id: Mapped[str | None] = mapped_column(ForeignKey("habilidades.id"))
    curso: Mapped[str | None] = mapped_column(Text)  # 'curso-alterado': agrupa el examen de un curso
    documento_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("documentos.id", ondelete="SET NULL"))
    cita_verificada: Mapped[bool] = _bool(False)
    dificultad_b: Mapped[float] = mapped_column(REAL, nullable=False, default=0.0, server_default=text("0"))
    creada_por: Mapped[uuid.UUID | None] = _perfil_que_hizo()
    revisada_por: Mapped[uuid.UUID | None] = _perfil_que_hizo()
    creada: Mapped[datetime] = _creado()
    actualizada: Mapped[datetime] = _creado()

    habilidad: Mapped[Habilidad | None] = relationship()
    documento: Mapped[Documento | None] = relationship()


class RespuestaPregunta(Base):
    """Lo que eligió un usuario en una pregunta y si acertó."""

    __tablename__ = "respuestas_preguntas"
    __table_args__ = (
        CheckConstraint("elegida between 0 and 4", name="respuestas_preguntas_elegida_check"),
        Index("respuestas_preguntas_servidor_creada_idx", "servidor_id", "creada"),
        Index("respuestas_preguntas_pregunta_idx", "pregunta_id"),
    )

    id: Mapped[uuid.UUID] = _id_uuid()
    servidor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("servidores.id"), nullable=False)
    pregunta_id: Mapped[str] = mapped_column(ForeignKey("preguntas.id"), nullable=False)
    elegida: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    correcta: Mapped[bool] = mapped_column(Boolean, nullable=False)
    creada: Mapped[datetime] = _creado()

    pregunta: Mapped[Pregunta] = relationship()


class Dominio(Base):
    """Estado del motor por servidor y habilidad (SPEC §8): BKT en `p_dominio` y Elo de la persona en `theta`."""

    __tablename__ = "dominio"
    __table_args__ = (
        CheckConstraint("p_dominio between 0 and 1", name="dominio_p_dominio_check"),
        CheckConstraint("intentos >= 0", name="dominio_intentos_check"),
    )

    servidor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("servidores.id"), primary_key=True)
    habilidad_id: Mapped[str] = mapped_column(ForeignKey("habilidades.id"), primary_key=True)
    p_dominio: Mapped[float] = mapped_column(REAL, nullable=False, default=P_L0, server_default=text("0.30"))
    theta: Mapped[float] = mapped_column(REAL, nullable=False, default=0.0, server_default=text("0"))
    intentos: Mapped[int] = _entero()
    dominada_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # repaso a 1, 3 y 7 días
    actualizado: Mapped[datetime] = _creado()


class Evento(Base):
    """Registro de uso para los indicadores oficiales (uso activo mensual, recordación a 3 meses, etc.)."""

    __tablename__ = "eventos"
    __table_args__ = (
        Index("eventos_tipo_creado_idx", "tipo", "creado"),
        Index("eventos_perfil_creado_idx", "perfil_id", "creado"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    perfil_id: Mapped[uuid.UUID | None] = _perfil_que_hizo()
    tipo: Mapped[str] = mapped_column(Text, nullable=False)  # 'ingreso', 'respuesta_pregunta', ...
    datos: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb"))
    creado: Mapped[datetime] = _creado()


class Notificacion(Base):
    """Un aviso en la app (`notificacion`). `leida` en el contrato es `leida_en is not null`."""

    __tablename__ = "notificaciones"
    __table_args__ = (
        CheckConstraint(_en("tipo", TIPOS_NOTIFICACION), name="notificaciones_tipo_check"),
        # Solo rutas internas: empieza con / y no con // ni /\ (que el navegador lee como otro sitio).
        CheckConstraint("url ~ '^/([^/\\\\]|$)'", name="notificaciones_url_check"),
        Index("notificaciones_perfil_creada_idx", "perfil_id", text("creada desc")),
        Index("notificaciones_sin_leer_idx", "perfil_id", postgresql_where=text("leida_en is null")),
    )

    id: Mapped[uuid.UUID] = _id_uuid()
    perfil_id: Mapped[uuid.UUID] = _perfil_dueno()
    tipo: Mapped[str] = mapped_column(Text, nullable=False)
    titulo: Mapped[str] = mapped_column(Text, nullable=False)
    cuerpo: Mapped[str] = mapped_column(Text, nullable=False)
    url: Mapped[str | None] = mapped_column(Text)
    leida_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    creada: Mapped[datetime] = _creado()


class SuscripcionPush(Base):
    """Una suscripción push de un navegador (`suscripcion_push`). Una persona puede tener varias."""

    __tablename__ = "suscripciones_push"
    __table_args__ = (Index("suscripciones_push_perfil_idx", "perfil_id"),)

    id: Mapped[uuid.UUID] = _id_uuid()
    perfil_id: Mapped[uuid.UUID] = _perfil_dueno()
    endpoint: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    p256dh: Mapped[str] = mapped_column(Text, nullable=False)
    auth: Mapped[str] = mapped_column(Text, nullable=False)
    user_agent: Mapped[str | None] = mapped_column(Text)
    creada: Mapped[datetime] = _creado()


class PreferenciasNotificacion(Base):
    """Recordatorio diario y push (`preferencias_notificacion`). Sin fila, valen los valores por defecto.

    Reemplaza a `servidores.hora_aviso`, que queda sin uso."""

    __tablename__ = "preferencias_notificacion"
    __table_args__ = (
        CheckConstraint("hora_recordatorio between 0 and 23", name="preferencias_notificacion_hora_recordatorio_check"),
    )

    perfil_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("perfiles.id", ondelete="CASCADE"), primary_key=True)
    recordatorio_activo: Mapped[bool] = _bool(True)
    hora_recordatorio: Mapped[int | None] = mapped_column(SmallInteger)  # hora de Bogotá, 0 a 23
    push_activo: Mapped[bool] = _bool(False)
    actualizado: Mapped[datetime] = _creado()


TABLAS_SPRINT_1 = (
    "entidades",
    "servidores",
    "perfiles",
    "admins_iniciales",
    "habilidades",
    "casos",
    "respuestas",
    "juego",
    "rubricas",
)

TABLAS_SPRINT_3 = (
    "documentos",
    "preguntas",
    "respuestas_preguntas",
    "dominio",
    "eventos",
    "notificaciones",
    "suscripciones_push",
    "preferencias_notificacion",
)

TABLAS = (*TABLAS_SPRINT_1, *TABLAS_SPRINT_3)

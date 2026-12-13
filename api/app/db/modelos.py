"""Modelos SQLAlchemy 2 de las tablas (SPEC §4).

Reflejan las migraciones (0001 y 0004 para el sprint 1, 0005 para el sprint 3, 0007 para las dimensiones,
0008 para los juegos de confianza, 0012 para los juegos con IA, 0009 para la sesión diaria, 0013 para la liga, 0011 para juegos rápidos y 0014 para las fotos del dominio); si cambia una tabla, se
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
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

ROLES = ("admin", "usuario")
CANALES = ("ventanilla", "telefono", "digital")
CANALES_REGISTRO = ("presencial", "telefonico", "virtual", "escrito")  # 0015: el canal que declara cada persona
DIMENSIONES = ("tecnica", "socioemocional", "estrategica")  # las tres de la hoja del reto (0007)
RONDAS_CONFIANZA = ("base", "semana4", "semana8")
JUEGOS_CONFIANZA = ("dictador", "ultimatum", "confianza", "bienes_publicos")
ORIGENES_INICIO = ("popup_random", "boton_normal")  # D17: por dónde empezó cada práctica
DIVISIONES_LIGA = ("bronce", "plata", "oro", "diamante")  # 0013
RESULTADOS_LIGA = ("sube", "baja", "se_queda")  # 0013
# Las diez habilidades y su dimensión (las crea la migración 0007).
DIMENSION_DE_HABILIDAD = {
    "protocolos_atencion": "tecnica",
    "atencion_diferencial": "tecnica",
    "gestion_peticiones": "tecnica",
    "lenguaje_claro": "tecnica",
    "empatia": "socioemocional",
    "manejo_conflicto": "socioemocional",
    "autocuidado": "socioemocional",
    "orientacion_ciudadania": "estrategica",
    "trabajo_equipo": "estrategica",
    "adaptacion_aprendizaje": "estrategica",
}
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


def _dimension_por_defecto(contexto: Any) -> str:
    """Solo para habilidades creadas desde Python sin dimensión (pruebas): la de la tabla, o técnica.
    En la base la columna no tiene valor por defecto: las diez filas las crea la migración 0007."""
    return DIMENSION_DE_HABILIDAD.get(contexto.get_current_parameters().get("id"), "tecnica")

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
    sintetico: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))  # 0008
    pop_up_asignado: Mapped[bool | None] = mapped_column(Boolean)  # Z del 2SLS (D17); null = aún sin sortear
    pop_up_sorteado: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    creado: Mapped[datetime] = _creado()

    entidad: Mapped[Entidad | None] = relationship()


class Perfil(Base):
    """Quien entra (SPEC §14). Lo crea el disparador `crear_perfil` al primer ingreso."""

    __tablename__ = "perfiles"
    __table_args__ = (
        CheckConstraint(_en("rol", ROLES), name="perfiles_rol_check"),
        CheckConstraint(_en("canal", CANALES_REGISTRO), name="perfiles_canal_check"),  # 0015
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)  # = auth.users.id
    correo: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    nombre: Mapped[str | None] = mapped_column(Text)
    rol: Mapped[str] = mapped_column(Text, nullable=False, default="usuario", server_default="usuario")
    proveedor: Mapped[str | None] = mapped_column(Text)  # 'google', 'azure' o 'email' (cuentas demo)
    es_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    servidor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("servidores.id"), unique=True)
    creado: Mapped[datetime] = _creado()
    # 0015: lo que la persona declara en «Tu registro»; null hasta que lo complete.
    entidad: Mapped[str | None] = mapped_column(Text)
    canal: Mapped[str | None] = mapped_column(Text)
    registro_completo_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    servidor: Mapped[Servidor | None] = relationship()


class AdminInicial(Base):
    """Quien entra con uno de estos correos queda como admin. Los correos reales no van al repositorio."""

    __tablename__ = "admins_iniciales"

    correo: Mapped[str] = mapped_column(Text, primary_key=True)


class Habilidad(Base):
    __tablename__ = "habilidades"
    __table_args__ = (CheckConstraint(_en("dimension", DIMENSIONES), name="habilidades_dimension_check"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True)  # 'empatia', 'lenguaje_claro', ...
    nombre: Mapped[str] = mapped_column(Text, nullable=False)
    # técnica, socioemocional o estratégica (0007)
    dimension: Mapped[str] = mapped_column(Text, nullable=False, default=_dimension_por_defecto)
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
    fuentes: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)  # citas del Manual (0012)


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
        # 0009: una pregunta aprobada siempre entrena una habilidad (el grupo sale de ella, ver el disparador).
        CheckConstraint("estado <> 'aprobada' or habilidad_id is not null", name="preguntas_aprobada_con_habilidad_check"),
        CheckConstraint(
            "imagen is null or (jsonb_typeof(imagen) = 'object' and imagen ? 'url' and imagen ? 'alt')",
            name="preguntas_imagen_check",
        ),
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
    # none_as_null: sin imagen se guarda NULL de SQL, no el null de JSON (la restricción solo acepta objetos)
    imagen: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))  # formato `imagen`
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


# --- Juegos de confianza y pop-up aleatorio (migración 0008) --------------------------------------


class ConsentimientoConfianza(Base):
    """Quién aceptó jugar los juegos de confianza (voluntario, anónimo, no es evaluación)."""

    __tablename__ = "consentimientos_confianza"

    servidor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("servidores.id", ondelete="CASCADE"), primary_key=True)
    version: Mapped[str] = mapped_column(Text, nullable=False)
    aceptado: Mapped[datetime] = _creado()


class DecisionConfianza(Base):
    """Una persona, una ronda, un juego. Con el método de estrategia `decision` trae los dos roles (SPEC §4)."""

    __tablename__ = "decisiones_confianza"
    __table_args__ = (
        CheckConstraint(_en("ronda", RONDAS_CONFIANZA), name="decisiones_confianza_ronda_check"),
        CheckConstraint(_en("juego", JUEGOS_CONFIANZA), name="decisiones_confianza_juego_check"),
        CheckConstraint("jsonb_typeof(decision) = 'object'", name="decisiones_confianza_decision_check"),
        UniqueConstraint("servidor_id", "ronda", "juego", name="decisiones_confianza_servidor_id_ronda_juego_key"),
        Index("decisiones_confianza_ronda_juego_idx", "ronda", "juego"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    servidor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("servidores.id", ondelete="CASCADE"), nullable=False)
    ronda: Mapped[str] = mapped_column(Text, nullable=False)
    juego: Mapped[str] = mapped_column(Text, nullable=False)
    decision: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    sintetico: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    creado: Mapped[datetime] = _creado()


class ResultadoConfianza(Base):
    """El emparejamiento asíncrono de una decisión: con quién (ids de decisiones) y cuántas fichas ganó."""

    __tablename__ = "resultados_confianza"
    __table_args__ = (
        CheckConstraint("jsonb_typeof(contrapartes) = 'array'", name="resultados_confianza_contrapartes_check"),
        CheckConstraint("fichas >= 0", name="resultados_confianza_fichas_check"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    decision_id: Mapped[int] = mapped_column(
        ForeignKey("decisiones_confianza.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    contrapartes: Mapped[list[int]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    fichas: Mapped[int] = mapped_column(Integer, nullable=False)
    detalle: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    creado: Mapped[datetime] = _creado()


class InicioPractica(Base):
    """Cada inicio de práctica y su origen (D17): con ellos se cuenta D, la práctica efectiva acumulada."""

    __tablename__ = "inicios_practica"
    __table_args__ = (
        CheckConstraint(_en("origen", ORIGENES_INICIO), name="inicios_practica_origen_check"),
        Index("inicios_practica_servidor_creado_idx", "servidor_id", "creado"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    servidor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("servidores.id", ondelete="CASCADE"), nullable=False)
    origen: Mapped[str] = mapped_column(Text, nullable=False)
    creado: Mapped[datetime] = _creado()


# --- Sesión diaria y LinUCB (migración 0009, agente T) ---------------------------------------------

MOMENTOS_SESION = ("calentamiento", "reto", "bonus")
JUEGOS_SESION = ("pregunta_manual", "que_le_falto", "la_fila", "termometro", "conversacion", "traducelo_claro")
MOTIVOS_PLAN = ("repaso", "mas_debil")


class PlanSesion(Base):
    """Un momento del plan de una persona para un día (SPEC §8.6): qué juego, qué habilidad, el contexto que vio
    LinUCB y el P(L) de antes. Cuando el momento se hace, `hecho` y `recompensa` (cuánto subió P(L))."""

    __tablename__ = "planes_sesion"
    __table_args__ = (
        CheckConstraint(_en("momento", MOMENTOS_SESION), name="planes_sesion_momento_check"),
        CheckConstraint(_en("juego", JUEGOS_SESION), name="planes_sesion_juego_check"),
        CheckConstraint(_en("motivo", MOTIVOS_PLAN), name="planes_sesion_motivo_check"),
        CheckConstraint("jsonb_typeof(contexto) = 'array'", name="planes_sesion_contexto_check"),
        CheckConstraint("p_antes between 0 and 1", name="planes_sesion_p_antes_check"),
        UniqueConstraint("servidor_id", "fecha", "momento", name="planes_sesion_servidor_id_fecha_momento_key"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    servidor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("servidores.id", ondelete="CASCADE"), nullable=False)
    fecha: Mapped[date] = mapped_column(Date, nullable=False)  # día en hora de Bogotá
    momento: Mapped[str] = mapped_column(Text, nullable=False)
    juego: Mapped[str] = mapped_column(Text, nullable=False)
    habilidad_id: Mapped[str] = mapped_column(ForeignKey("habilidades.id"), nullable=False)
    motivo: Mapped[str] = mapped_column(Text, nullable=False)
    contexto: Mapped[list[float]] = mapped_column(JSONB, nullable=False)
    p_antes: Mapped[float] = mapped_column(REAL, nullable=False)
    hecho: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    recompensa: Mapped[float | None] = mapped_column(REAL)
    creado: Mapped[datetime] = _creado()


class BrazoLinUCB(Base):
    """Estado de LinUCB para un juego dentro de un momento: A⁻¹ (d × d) y b (d), en JSON. Es de toda la app."""

    __tablename__ = "linucb_brazos"
    __table_args__ = (
        CheckConstraint(_en("momento", MOMENTOS_SESION), name="linucb_brazos_momento_check"),
        CheckConstraint(_en("juego", JUEGOS_SESION), name="linucb_brazos_juego_check"),
        CheckConstraint("jsonb_typeof(a_inv) = 'array'", name="linucb_brazos_a_inv_check"),
        CheckConstraint("jsonb_typeof(b) = 'array'", name="linucb_brazos_b_check"),
        CheckConstraint("n >= 0", name="linucb_brazos_n_check"),
    )

    momento: Mapped[str] = mapped_column(Text, primary_key=True)
    juego: Mapped[str] = mapped_column(Text, primary_key=True)
    a_inv: Mapped[list[list[float]]] = mapped_column(JSONB, nullable=False)
    b: Mapped[list[float]] = mapped_column(JSONB, nullable=False)
    n: Mapped[int] = _entero()
    actualizado: Mapped[datetime] = _creado()



# --- Juegos sin IA: ¿Qué le faltó?, Termómetro y La fila (migración 0011) -------------------------------

JUEGOS_RAPIDOS = ("que_le_falto", "termometro", "la_fila")  # juegos sin IA con casos en juegos_items (0011)
ESTADOS_JUEGO_ITEM = ("borrador", "aprobado", "descartado")
MOMENTOS_SESION = ("calentamiento", "reto", "bonus")


class JuegoItem(Base):
    """Un caso de ¿Qué le faltó?, Termómetro o La fila (0011). `contenido` es el ítem completo con la respuesta."""

    __tablename__ = "juegos_items"
    __table_args__ = (
        CheckConstraint(_en("juego", JUEGOS_RAPIDOS), name="juegos_items_juego_check"),
        CheckConstraint("cardinality(habilidades) >= 1", name="juegos_items_habilidades_check"),
        CheckConstraint("jsonb_typeof(contenido) = 'object'", name="juegos_items_contenido_check"),
        CheckConstraint(_en("estado", ESTADOS_JUEGO_ITEM), name="juegos_items_estado_check"),
        Index("juegos_items_juego_estado_idx", "juego", "estado"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    juego: Mapped[str] = mapped_column(Text, nullable=False)
    titulo: Mapped[str] = mapped_column(Text, nullable=False)
    habilidades: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    contenido: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    dificultad_b: Mapped[float] = mapped_column(REAL, nullable=False, default=0.0, server_default=text("0"))
    estado: Mapped[str] = mapped_column(Text, nullable=False, default="borrador", server_default=text("'borrador'"))
    actualizado: Mapped[datetime] = _creado()


class JuegoRespuesta(Base):
    """Una partida calificada de un juego sin IA: qué respondió, cuántos aciertos y en qué momento de la sesión."""

    __tablename__ = "juegos_respuestas"
    __table_args__ = (
        CheckConstraint(_en("juego", JUEGOS_RAPIDOS), name="juegos_respuestas_juego_check"),
        CheckConstraint(_en("momento", MOMENTOS_SESION), name="juegos_respuestas_momento_check"),
        CheckConstraint("jsonb_typeof(respuesta) = 'object'", name="juegos_respuestas_respuesta_check"),
        CheckConstraint("aciertos >= 0", name="juegos_respuestas_aciertos_check"),
        CheckConstraint("total >= 0", name="juegos_respuestas_total_check"),
        Index("juegos_respuestas_servidor_creada_idx", "servidor_id", "creada"),
        Index("juegos_respuestas_item_idx", "item_id"),
    )

    id: Mapped[uuid.UUID] = _id_uuid()
    servidor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("servidores.id", ondelete="CASCADE"), nullable=False)
    item_id: Mapped[str] = mapped_column(ForeignKey("juegos_items.id"), nullable=False)
    juego: Mapped[str] = mapped_column(Text, nullable=False)
    momento: Mapped[str | None] = mapped_column(Text)
    respuesta: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    aciertos: Mapped[int] = mapped_column(Integer, nullable=False)
    total: Mapped[int] = mapped_column(Integer, nullable=False)
    creada: Mapped[datetime] = _creado()


# --- Juegos de producir con Claude: conversación y Tradúcelo claro (migración 0012) ------------------------

MOMENTOS = ("calentamiento", "reto", "bonus")
ESTADOS_CONVERSACION = ("abierta", "calificada")
AUTORES_TURNO = ("ciudadano", "servidor")


class Conversacion(Base):
    """Una conversación con el ciudadano simulado: el caso, el ánimo de la persona y, al final, la calificación."""

    __tablename__ = "conversaciones"
    __table_args__ = (
        CheckConstraint(_en("momento", MOMENTOS), name="conversaciones_momento_check"),
        CheckConstraint(_en("estado", ESTADOS_CONVERSACION), name="conversaciones_estado_check"),
        CheckConstraint("animo between 0 and 100", name="conversaciones_animo_check"),
        CheckConstraint(
            "calificacion is null or jsonb_typeof(calificacion) = 'object'", name="conversaciones_calificacion_check"
        ),
        Index("conversaciones_servidor_creado_idx", "servidor_id", "creado"),
    )

    id: Mapped[uuid.UUID] = _id_uuid()
    servidor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("servidores.id", ondelete="CASCADE"), nullable=False)
    caso_id: Mapped[str] = mapped_column(ForeignKey("casos.id"), nullable=False)
    habilidad_id: Mapped[str | None] = mapped_column(ForeignKey("habilidades.id"))
    momento: Mapped[str | None] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(Text, nullable=False, default="abierta", server_default=text("'abierta'"))
    animo: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    calificacion: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    creado: Mapped[datetime] = _creado()
    cerrado: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TurnoConversacion(Base):
    """Un mensaje de la conversación. El turno 0 es el primer mensaje del ciudadano (el enunciado del caso)."""

    __tablename__ = "turnos_conversacion"
    __table_args__ = (
        CheckConstraint("n >= 0", name="turnos_conversacion_n_check"),
        CheckConstraint(_en("autor", AUTORES_TURNO), name="turnos_conversacion_autor_check"),
        CheckConstraint("char_length(texto) between 1 and 2000", name="turnos_conversacion_texto_check"),
        CheckConstraint("animo between 0 and 100", name="turnos_conversacion_animo_check"),
        UniqueConstraint("conversacion_id", "n", name="turnos_conversacion_conversacion_id_n_key"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    conversacion_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversaciones.id", ondelete="CASCADE"), nullable=False
    )
    n: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    autor: Mapped[str] = mapped_column(Text, nullable=False)
    texto: Mapped[str] = mapped_column(Text, nullable=False)
    animo: Mapped[int | None] = mapped_column(SmallInteger)
    creado: Mapped[datetime] = _creado()


class FraseTraducelo(Base):
    """Una frase de funcionario de `contenido/juegos/traducelo_claro.json` (contrato `traducelo_contenido`)."""

    __tablename__ = "frases_traducelo"
    __table_args__ = (CheckConstraint("tiempo_s between 20 and 120", name="frases_traducelo_tiempo_s_check"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True)  # 'tc-001'
    titulo: Mapped[str] = mapped_column(Text, nullable=False)
    contexto: Mapped[str] = mapped_column(Text, nullable=False)
    frase_funcionario: Mapped[str] = mapped_column(Text, nullable=False)
    problemas: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    datos_obligatorios: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    version_clara: Mapped[str] = mapped_column(Text, nullable=False)
    tiempo_s: Mapped[int] = _entero(SmallInteger, 40)
    habilidades: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    dificultad_b: Mapped[float] = mapped_column(REAL, nullable=False, default=0.0, server_default=text("0"))
    fuentes: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    orden: Mapped[int] = mapped_column(Integer, nullable=False)


class IntentoTraducelo(Base):
    """Lo que escribió la persona para una frase y la calificación del evaluador."""

    __tablename__ = "intentos_traducelo"
    __table_args__ = (
        CheckConstraint("char_length(texto) between 1 and 2000", name="intentos_traducelo_texto_check"),
        CheckConstraint(_en("momento", MOMENTOS), name="intentos_traducelo_momento_check"),
        Index("intentos_traducelo_servidor_creado_idx", "servidor_id", "creado"),
    )

    id: Mapped[uuid.UUID] = _id_uuid()
    servidor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("servidores.id", ondelete="CASCADE"), nullable=False)
    frase_id: Mapped[str] = mapped_column(ForeignKey("frases_traducelo.id"), nullable=False)
    texto: Mapped[str] = mapped_column(Text, nullable=False)
    segundos: Mapped[float | None] = mapped_column(REAL)
    momento: Mapped[str | None] = mapped_column(Text)
    calificacion: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    creado: Mapped[datetime] = _creado()


class UsoIa(Base):
    """Cada llamada a Claude: tokens y costo estimado en dólares. Con ella se aplica el tope diario (HAC-52)."""

    __tablename__ = "uso_ia"
    __table_args__ = (
        CheckConstraint("tokens_entrada >= 0", name="uso_ia_tokens_entrada_check"),
        CheckConstraint("tokens_salida >= 0", name="uso_ia_tokens_salida_check"),
        CheckConstraint("costo_usd >= 0", name="uso_ia_costo_usd_check"),
        Index("uso_ia_creado_idx", "creado"),
        Index("uso_ia_perfil_creado_idx", "perfil_id", "creado"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    perfil_id: Mapped[uuid.UUID | None] = _perfil_que_hizo()
    juego: Mapped[str] = mapped_column(Text, nullable=False)
    agente: Mapped[str] = mapped_column(Text, nullable=False)
    modelo: Mapped[str] = mapped_column(Text, nullable=False)
    tokens_entrada: Mapped[int] = _entero()
    tokens_salida: Mapped[int] = _entero()
    costo_usd: Mapped[float] = mapped_column(REAL, nullable=False, default=0.0, server_default=text("0"))
    creado: Mapped[datetime] = _creado()

class FotoDominio(Base):
    """P(L) de cada habilidad en el momento de cada ronda de confianza (0014, HAC-34): Y_0 e Y_t del dominio.
    `dominio` guarda solo el estado de hoy; esta tabla guarda la foto de la base, la semana 4 y la semana 8."""

    __tablename__ = "fotos_dominio"
    __table_args__ = (
        CheckConstraint(_en("ronda", RONDAS_CONFIANZA), name="fotos_dominio_ronda_check"),
        CheckConstraint("p_dominio between 0 and 1", name="fotos_dominio_p_dominio_check"),
    )

    servidor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("servidores.id", ondelete="CASCADE"), primary_key=True)
    ronda: Mapped[str] = mapped_column(Text, primary_key=True)
    habilidad_id: Mapped[str] = mapped_column(ForeignKey("habilidades.id"), primary_key=True)
    p_dominio: Mapped[float] = mapped_column(REAL, nullable=False)
    creado: Mapped[datetime] = _creado()


# --- Liga semanal y ranking opcional (migración 0013) ---------------------------------------------


class LigaSemanal(Base):
    """División y grupo de una persona real en una semana (lunes de Bogotá). `resultado` y `posicion_final` se
    llenan al pasar a la semana siguiente. Los jugadores sintéticos no se guardan aquí (ver gamificacion/liga.py)."""

    __tablename__ = "liga_semanal"
    __table_args__ = (
        CheckConstraint(_en("division", DIVISIONES_LIGA), name="liga_semanal_division_check"),
        CheckConstraint("grupo >= 0", name="liga_semanal_grupo_check"),
        CheckConstraint(_en("resultado", RESULTADOS_LIGA), name="liga_semanal_resultado_check"),
        CheckConstraint("posicion_final >= 1", name="liga_semanal_posicion_final_check"),
        Index("liga_semanal_grupo_idx", "semana", "division", "grupo"),
        Index("liga_semanal_servidor_idx", "servidor_id", "semana"),
    )

    semana: Mapped[date] = mapped_column(Date, primary_key=True)
    servidor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("servidores.id", ondelete="CASCADE"), primary_key=True
    )
    division: Mapped[str] = mapped_column(Text, nullable=False)
    grupo: Mapped[int] = mapped_column(Integer, nullable=False)
    resultado: Mapped[str | None] = mapped_column(Text)
    posicion_final: Mapped[int | None] = mapped_column(Integer)
    creado: Mapped[datetime] = _creado()


class PreferenciasJuego(Base):
    """Si la persona quiere aparecer en la liga (D23). Sin fila, aparece con su alias."""

    __tablename__ = "preferencias_juego"

    servidor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("servidores.id", ondelete="CASCADE"), primary_key=True)
    en_liga: Mapped[bool] = _bool(True)
    actualizado: Mapped[datetime] = _creado()


class EncuestaSatisfaccion(Base):
    """Encuesta corta de satisfacción laboral del servidor (3 ítems de 1 a 5, voluntaria). Un ítem saltado es null;
    `omitida` es «ahora no». Solo para el indicador oficial en agregados de 10 o más, nunca para evaluar a nadie."""

    __tablename__ = "encuesta_satisfaccion"
    __table_args__ = (
        CheckConstraint("preparado between 1 and 5", name="encuesta_satisfaccion_preparado_check"),
        CheckConstraint("valorado between 1 and 5", name="encuesta_satisfaccion_valorado_check"),
        CheckConstraint("satisfecho between 1 and 5", name="encuesta_satisfaccion_satisfecho_check"),
        CheckConstraint(
            "not omitida or (preparado is null and valorado is null and satisfecho is null)",
            name="encuesta_satisfaccion_omitida_check",
        ),
        Index("encuesta_satisfaccion_servidor_idx", "servidor_id", "creado"),
    )

    id: Mapped[uuid.UUID] = _id_uuid()
    servidor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("servidores.id", ondelete="CASCADE"), nullable=False)
    preparado: Mapped[int | None] = mapped_column(SmallInteger)
    valorado: Mapped[int | None] = mapped_column(SmallInteger)
    satisfecho: Mapped[int | None] = mapped_column(SmallInteger)
    omitida: Mapped[bool] = _bool(False)
    creado: Mapped[datetime] = _creado()


class AutorizacionDatos(Base):
    """Constancia de cada autorización o retiro (Ley 1581 de 2012). Nunca se sobrescribe: retirar agrega una fila."""

    __tablename__ = "autorizaciones_datos"
    __table_args__ = (
        CheckConstraint("char_length(user_agent) <= 300", name="autorizaciones_datos_user_agent_check"),
        Index("autorizaciones_datos_perfil_creado_idx", "perfil_id", "creado"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    perfil_id: Mapped[uuid.UUID] = _perfil_dueno()
    version_texto: Mapped[str] = mapped_column(Text, nullable=False)
    acepta: Mapped[bool] = mapped_column(Boolean, nullable=False)
    user_agent: Mapped[str | None] = mapped_column(Text)  # recortado; sin IP
    creado: Mapped[datetime] = _creado()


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

TABLAS_CONFIANZA = ("consentimientos_confianza", "decisiones_confianza", "resultados_confianza", "inicios_practica")

TABLAS_SESION = ("planes_sesion", "linucb_brazos")
TABLAS_JUEGOS_IA = ("conversaciones", "turnos_conversacion", "frases_traducelo", "intentos_traducelo", "uso_ia")
TABLAS_IMPACTO = ("fotos_dominio",)  # 0014

TABLAS_JUEGOS = ("juegos_items", "juegos_respuestas")
TABLAS_GAMIFICACION = ("liga_semanal", "preferencias_juego", "encuesta_satisfaccion")  # 0013
TABLAS_REGISTRO = ("autorizaciones_datos",)  # 0015

TABLAS = (
    *TABLAS_SPRINT_1,
    *TABLAS_SPRINT_3,
    *TABLAS_CONFIANZA,
    *TABLAS_JUEGOS_IA,
    *TABLAS_SESION,
    *TABLAS_GAMIFICACION,
    *TABLAS_JUEGOS,
    *TABLAS_IMPACTO,
    *TABLAS_REGISTRO,
)

"""Los modelos SQLAlchemy importan y compilan para Postgres (sin conectarse)."""

import json
import pathlib

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

from app.db import modelos

SCHEMAS = pathlib.Path(__file__).resolve().parents[2] / "contratos" / "schemas"


def test_modelos_de_todas_las_tablas():
    assert set(modelos.Base.metadata.tables) == set(modelos.TABLAS)
    assert set(modelos.TABLAS) == {
        *modelos.TABLAS_SPRINT_1, *modelos.TABLAS_SPRINT_3, *modelos.TABLAS_CONFIANZA, *modelos.TABLAS_JUEGOS_IA,
        *modelos.TABLAS_SESION,
        *modelos.TABLAS_GAMIFICACION,
        *modelos.TABLAS_JUEGOS,
        *modelos.TABLAS_IMPACTO,
        *modelos.TABLAS_REGISTRO,
    }
    for tabla in modelos.Base.metadata.sorted_tables:
        CreateTable(tabla).compile(dialect=postgresql.dialect())
        for indice in tabla.indexes:
            CreateIndex(indice).compile(dialect=postgresql.dialect())


def test_ningun_modelo_apunta_a_auth():
    for tabla in modelos.Base.metadata.tables.values():
        for llave in tabla.foreign_keys:
            assert not llave.target_fullname.startswith("auth."), llave.target_fullname


def test_valores_por_defecto_en_python():
    perfil = modelos.Perfil.__table__.c
    assert perfil.rol.default.arg == "usuario" and perfil.es_demo.default.arg is False
    juego = modelos.Juego.__table__.c
    assert juego.racha.default.arg == 0 and juego.xp_total.default.arg == 0 and juego.xp_semana.default.arg == 0
    assert modelos.Caso.__table__.c.canal.nullable is False


def test_valores_por_defecto_del_sprint_3():
    pregunta = modelos.Pregunta.__table__.c
    assert pregunta.estado.default.arg == "borrador" and pregunta.cita_verificada.default.arg is False
    assert pregunta.dificultad_b.default.arg == 0.0
    dominio = modelos.Dominio.__table__.c
    assert dominio.p_dominio.default.arg == 0.30  # P(L0), SPEC §8.1
    assert dominio.theta.default.arg == 0.0 and dominio.intentos.default.arg == 0
    assert modelos.Dominio.__table__.primary_key.columns.keys() == ["servidor_id", "habilidad_id"]
    preferencias = modelos.PreferenciasNotificacion.__table__.c
    assert preferencias.recordatorio_activo.default.arg is True and preferencias.push_activo.default.arg is False
    assert preferencias.hora_recordatorio.nullable is True
    assert modelos.Documento.__table__.c.estado.default.arg == "listo"


def test_los_enums_de_los_modelos_son_los_de_los_contratos():
    def enum(nombre: str, campo: str) -> set[str]:
        return set(json.loads((SCHEMAS / f"{nombre}.schema.json").read_text(encoding="utf-8"))["properties"][campo]["enum"])

    assert set(modelos.TIPOS_PREGUNTA) == enum("pregunta_admin", "tipo")
    assert set(modelos.ESTADOS_PREGUNTA) == enum("pregunta_admin", "estado")
    assert set(modelos.ORIGENES_PREGUNTA) == enum("pregunta_admin", "origen")
    assert set(modelos.GRUPOS) == enum("pregunta_admin", "grupo")
    assert set(modelos.ESTADOS_DOCUMENTO) == enum("documento", "estado")
    assert set(modelos.TIPOS_NOTIFICACION) == enum("notificacion", "tipo")


def test_lo_que_es_del_perfil_se_borra_con_el_y_lo_demas_queda_en_null():
    def ondelete(modelo, columna: str) -> str | None:
        [llave] = modelo.__table__.c[columna].foreign_keys
        return llave.ondelete

    for modelo in (modelos.Notificacion, modelos.SuscripcionPush, modelos.PreferenciasNotificacion):
        assert ondelete(modelo, "perfil_id") == "CASCADE"
    assert ondelete(modelos.Evento, "perfil_id") == "SET NULL"
    assert ondelete(modelos.Documento, "subido_por") == "SET NULL"
    assert ondelete(modelos.Pregunta, "creada_por") == "SET NULL" and ondelete(modelos.Pregunta, "revisada_por") == "SET NULL"
    assert ondelete(modelos.Pregunta, "documento_id") == "SET NULL"


def test_imagen_vacia_se_guarda_como_null_de_sql():
    # El null de JSON lo rechazaría preguntas_imagen_check; sin imagen debe ir NULL de SQL.
    assert modelos.Pregunta.__table__.c.imagen.type.none_as_null is True


def test_0015_registro_en_perfiles_y_autorizaciones_que_no_se_sobrescriben():
    perfil = modelos.Perfil.__table__.c
    for columna in ("entidad", "canal", "registro_completo_en"):
        assert perfil[columna].nullable is True
    assert set(modelos.CANALES_REGISTRO) == {"presencial", "telefonico", "virtual", "escrito"}
    autorizacion = modelos.AutorizacionDatos.__table__.c
    assert {c.name for c in autorizacion} == {"id", "perfil_id", "version_texto", "acepta", "user_agent", "creado"}
    [llave] = autorizacion.perfil_id.foreign_keys
    assert llave.ondelete == "CASCADE"
    assert autorizacion.acepta.nullable is False and autorizacion.user_agent.nullable is True

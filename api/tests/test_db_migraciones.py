"""Migraciones sin base de datos: `alembic upgrade head --sql` (modo offline) con una URL ficticia."""

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from app.db.modelos import TABLAS, TABLAS_SPRINT_3, Base

API = Path(__file__).resolve().parents[1]
URL_FICTICIA = "postgresql://ficticio:ficticio@localhost:5432/ficticio"
CONDICION_AUTH = "if exists (select 1 from information_schema.schemata where schema_name = 'auth') then"


def _alembic(*args: str) -> str:
    r = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", str(API / "alembic.ini"), *args],
        cwd=API,
        env={**os.environ, "DATABASE_URL": URL_FICTICIA},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_una_sola_cadena_y_0005_es_la_cabeza():
    from alembic.config import Config as ConfigAlembic
    from alembic.script import ScriptDirectory

    guion = ScriptDirectory.from_config(ConfigAlembic(str(API / "alembic.ini")))
    assert guion.get_heads() == ["0005"]
    assert [r.revision for r in guion.walk_revisions()] == ["0005", "0004", "0003", "0002", "0001"]


@pytest.fixture(scope="module")
def sql() -> str:
    return _alembic("upgrade", "head", "--sql")


@pytest.fixture(scope="module")
def sql_bajada() -> str:
    return _alembic("downgrade", "head:base", "--sql")


def _bloques_do(texto: str) -> list[str]:
    return re.findall(r"^do \$\$\n.*?\n\$\$;", texto, flags=re.S | re.M)


def _tablas_creadas(texto: str) -> dict[str, str]:
    return dict(re.findall(r"^create table public\.(\w+) \(\n(.*?)\n\);", texto, flags=re.S | re.M))


def test_genera_todas_las_migraciones_en_una_transaccion(sql):
    assert sql.startswith("BEGIN;")
    assert "-- Running upgrade  -> 0001" in sql
    for anterior, siguiente in (("0001", "0002"), ("0002", "0003"), ("0003", "0004"), ("0004", "0005")):
        assert f"-- Running upgrade {anterior} -> {siguiente}" in sql
    assert sql.count("BEGIN;") == 1
    assert sql.rstrip().endswith("COMMIT;")


def test_crea_las_extensiones(sql):
    assert "create extension if not exists vector;" in sql
    assert "create extension if not exists pgcrypto;" in sql


def test_crea_todas_las_tablas(sql):
    assert set(_tablas_creadas(sql)) == set(TABLAS)


@pytest.mark.parametrize("tabla", [*TABLAS, "alembic_version"])
def test_rls_activado_en_cada_tabla(sql, tabla):
    assert f"alter table public.{tabla} enable row level security;" in sql


def test_sin_politicas_rls(sql):
    assert "create policy" not in sql.lower()


def test_casos_lleva_canal(sql):
    casos = _tablas_creadas(sql)["casos"]
    assert "canal text not null check (canal in ('ventanilla','telefono','digital'))" in casos


def test_disparador_y_llave_a_auth_solo_si_existe_el_esquema_auth(sql):
    bloques = [b for b in _bloques_do(sql) if "create or replace function public.crear_perfil" in b]
    assert len(bloques) == 1
    bloque = bloques[0]
    assert bloque.splitlines()[2].strip() == CONDICION_AUTH
    assert "add constraint perfiles_id_fkey foreign key (id) references auth.users(id) on delete cascade" in bloque
    assert "create or replace function public.crear_perfil() returns trigger" in bloque
    assert "security definer set search_path = public" in bloque
    assert "create trigger al_crear_usuario after insert on auth.users" in bloque
    assert "for each row execute function public.crear_perfil()" in bloque
    # Admin si el correo está en admins_iniciales; si no, usuario con servidor y juego.
    assert "from public.admins_iniciales" in bloque
    assert "'admin', v_proveedor" in bloque and "'usuario', v_proveedor, s_id" in bloque
    assert "insert into public.servidores (alias)" in bloque
    assert "insert into public.juego (servidor_id) values (s_id)" in bloque
    assert "v_proveedor := new.raw_app_meta_data->>'provider'" in bloque
    # Fuera del bloque condicional nada toca el esquema auth (en Postgres local no existe).
    fuera = sql
    for b in _bloques_do(sql):
        fuera = fuera.replace(b, "")
    assert "auth." not in fuera


def test_semilla_de_entidades_y_habilidades(sql):
    for entidad in (
        "Secretaría General",
        "Secretaría de Movilidad",
        "Secretaría de Hacienda",
        "Secretaría de Salud",
        "Secretaría de Educación",
    ):
        assert f"('{entidad}')" in sql
    criterios = '\'["empatia","claridad","solucion","plazo"]\'::jsonb'
    for id_, nombre in (
        ("empatia", "Empatía"),
        ("lenguaje_claro", "Lenguaje claro"),
        ("manejo_conflicto", "Manejo de conflicto"),
        ("gestion_peticiones", "Gestión de peticiones"),
    ):
        assert f"('{id_}', '{nombre}', {criterios})" in sql


def test_ningun_correo_en_las_migraciones(sql):
    assert "insert into public.admins_iniciales" not in sql
    assert not re.search(r"[\w.+-]+@[\w-]+\.\w+", sql)


def _columnas(cuerpo: str) -> dict[str, str]:
    """Una línea por columna; las restricciones de tabla (constraint, primary key) no son columnas."""
    lineas = [linea.strip() for linea in cuerpo.splitlines()]
    return {
        linea.split()[0]: linea for linea in lineas if not linea.startswith(("constraint ", "primary key "))
    }


def test_modelos_coinciden_con_la_migracion(sql):
    tablas = _tablas_creadas(sql)
    assert set(Base.metadata.tables) == set(tablas)
    for nombre, tabla in Base.metadata.tables.items():
        columnas = _columnas(tablas[nombre])
        assert set(columnas) == set(tabla.columns.keys()), nombre
        for columna in tabla.columns:
            linea = columnas[columna.name]
            obligatoria = "not null" in linea or "primary key" in linea
            assert columna.nullable is not obligatoria, f"{nombre}.{columna.name}"
        llave = tabla.primary_key.columns.keys()
        if len(llave) > 1:
            assert f"primary key ({', '.join(llave)})" in tablas[nombre], nombre


def test_llaves_foraneas_de_los_modelos_coinciden_con_la_migracion(sql):
    """Cada llave del modelo apunta a la misma tabla y con el mismo `on delete` que en la migración."""
    tablas = _tablas_creadas(sql)
    for nombre, tabla in Base.metadata.tables.items():
        columnas = _columnas(tablas[nombre])
        for llave in tabla.foreign_keys:
            linea = columnas[llave.parent.name]
            destino = llave.column
            assert f"references public.{destino.table.name}({destino.name})" in linea, f"{nombre}.{llave.parent.name}"
            if llave.ondelete:
                assert f"on delete {llave.ondelete.lower()}" in linea, f"{nombre}.{llave.parent.name}"
            else:
                assert "on delete" not in linea, f"{nombre}.{llave.parent.name}"


def test_bajada_deshace_todo(sql_bajada):
    for tabla in TABLAS:
        assert f"drop table public.{tabla};" in sql_bajada
    assert "drop function if exists public.crear_perfil();" in sql_bajada
    bloque = next(b for b in _bloques_do(sql_bajada) if "al_crear_usuario" in b)
    assert CONDICION_AUTH in bloque


def test_las_llaves_publicas_no_ejecutan_crear_perfil(sql):
    """0003: la función del disparador no se puede llamar con anon ni authenticated (Security Advisor)."""
    bloques = [b for b in _bloques_do(sql) if "revoke execute on function public.crear_perfil()" in b]
    assert len(bloques) == 1
    for rol in ("public", "anon", "authenticated"):
        assert f"revoke execute on function public.crear_perfil() from {rol};" in bloques[0]
    assert "grant execute on function public.crear_perfil() to supabase_auth_admin;" in bloques[0]


# --- 0005: preguntas, motor, eventos y notificaciones -------------------------------------


def _restricciones(cuerpo: str) -> list[str]:
    return [linea.strip().rstrip(",") for linea in cuerpo.splitlines() if linea.strip().startswith("constraint ")]


def test_preguntas_cuidan_opciones_correcta_fuentes_y_aprobacion(sql):
    preguntas = _tablas_creadas(sql)["preguntas"]
    columnas = _columnas(preguntas)
    assert "check (tipo in ('opcion_multiple','verdadero_falso'))" in columnas["tipo"]
    assert "check (estado in ('borrador','aprobada','descartada'))" in columnas["estado"]
    assert "default 'borrador'" in columnas["estado"]
    assert "check (origen in ('semilla','manual','ia'))" in columnas["origen"]
    assert "check (grupo in ('tecnica','socioemocional','estrategica'))" in columnas["grupo"]
    assert "cita_verificada boolean not null default false" in columnas["cita_verificada"]
    restricciones = {r.split()[1]: r for r in _restricciones(preguntas)}
    assert set(restricciones) == {
        "preguntas_opciones_check",
        "preguntas_correcta_check",
        "preguntas_fuentes_check",
        "preguntas_aprobada_con_cita_check",
    }
    # verdadero_falso con 2 opciones y opcion_multiple con 4 o 5; la correcta, dentro de las opciones.
    assert "(tipo = 'verdadero_falso' and jsonb_array_length(opciones) = 2)" in restricciones["preguntas_opciones_check"]
    assert "jsonb_array_length(opciones) between 4 and 5" in restricciones["preguntas_opciones_check"]
    assert "correcta >= 0 and correcta <" in restricciones["preguntas_correcta_check"]
    assert "jsonb_array_length(fuentes) >= 1" in restricciones["preguntas_fuentes_check"]
    assert "estado <> 'aprobada' or cita_verificada" in restricciones["preguntas_aprobada_con_cita_check"]
    # jsonb_array_length falla con algo que no es arreglo: cada uso va protegido por jsonb_typeof.
    for nombre, restriccion in restricciones.items():
        if "jsonb_array_length" in restriccion:
            assert "jsonb_typeof" in restriccion, nombre


def test_dominio_es_por_servidor_y_habilidad_con_valores_iniciales_del_motor(sql):
    columnas = _columnas(_tablas_creadas(sql)["dominio"])
    assert "default 0.30" in columnas["p_dominio"]  # P(L0) del BKT, SPEC §8.1
    assert "check (p_dominio between 0 and 1)" in columnas["p_dominio"]
    assert "theta real not null default 0" in columnas["theta"]
    assert "intentos int not null default 0" in columnas["intentos"]


def test_notificaciones_solo_llevan_rutas_internas(sql):
    columnas = _columnas(_tablas_creadas(sql)["notificaciones"])
    assert "check (url ~ '^/([^/\\\\]|$)')" in columnas["url"]
    assert "leida_en timestamptz" == columnas["leida_en"].rstrip(",")


def test_preferencias_con_hora_de_0_a_23(sql):
    columnas = _columnas(_tablas_creadas(sql)["preferencias_notificacion"])
    assert "check (hora_recordatorio between 0 and 23)" in columnas["hora_recordatorio"]
    assert "default true" in columnas["recordatorio_activo"] and "default false" in columnas["push_activo"]


def test_eventos_con_identidad_e_indices_para_los_indicadores(sql):
    assert "id bigint generated always as identity primary key" in _tablas_creadas(sql)["eventos"]
    for indice in (
        "create index eventos_tipo_creado_idx on public.eventos (tipo, creado);",
        "create index eventos_perfil_creado_idx on public.eventos (perfil_id, creado);",
        "create index notificaciones_sin_leer_idx on public.notificaciones (perfil_id) where leida_en is null;",
        "create index preguntas_estado_habilidad_idx on public.preguntas (estado, habilidad_id);",
        "create index respuestas_preguntas_servidor_creada_idx on public.respuestas_preguntas (servidor_id, creada);",
    ):
        assert indice in sql


def test_indices_de_los_modelos_coinciden_con_la_migracion(sql):
    creados = set(re.findall(r"^create index (\w+) on public\.", sql, flags=re.M))
    en_modelos = {i.name for t in Base.metadata.tables.values() for i in t.indexes}
    assert creados == en_modelos


def test_bajada_de_0005_borra_sus_tablas_en_orden():
    bajada = _alembic("downgrade", "0005:0004", "--sql")
    borradas = re.findall(r"^drop table public\.(\w+);", bajada, flags=re.M)
    assert borradas == list(reversed(TABLAS_SPRINT_3))

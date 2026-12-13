"""Siembra del banco (HAC-24): conversión de cursos_ejemplo.json y de contenido/preguntas/, validación sin base y
upsert idempotente.

La carga corre contra SQLite en memoria (la base de `test_preguntas_admin.py`, con las reglas de la tabla
`preguntas` activas); la forma del SQL para Postgres se revisa compilándolo. Nunca se conecta a Supabase.
"""

import copy
import json
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session
from test_preguntas_admin import CITA_BUENA, CITA_INVENTADA, DOC_TEXTO, MARTA, motor_en_memoria, validar

from app.db import modelos as m
from scripts import cargar_preguntas

CURSOS = json.loads(cargar_preguntas.CURSOS.read_text(encoding="utf-8"))
CONTENIDO_REAL = cargar_preguntas.CONTENIDO_PREGUNTAS


@pytest.fixture(autouse=True)
def sin_contenido_del_repo(tmp_path, monkeypatch):
    """Las pruebas no dependen de lo que haya en contenido/preguntas/: por defecto apunta a una carpeta que no existe."""
    monkeypatch.setattr(cargar_preguntas, "CONTENIDO_PREGUNTAS", tmp_path / "sin-contenido")


@pytest.fixture
def preguntas() -> dict[str, dict]:
    convertidas, errores = cargar_preguntas.leer(cargar_preguntas.CURSOS)
    assert errores == []
    return {p["id"]: p for p in convertidas}


def _escribir(tmp_path: Path, datos: dict) -> Path:
    archivo = tmp_path / "cursos.json"
    archivo.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    return archivo


# Conversión ------------------------------------------------------------------------------------------------------


def test_convierte_las_25_preguntas_de_los_5_cursos(preguntas):
    assert len(preguntas) == 25
    examen = {p["id"]: (c["id"], p) for c in CURSOS["cursos"] for p in c["examen"]}
    assert set(preguntas) == set(examen)
    for id_, p in preguntas.items():
        validar("pregunta_admin", p)
        curso, original = examen[id_]
        assert (p["origen"], p["estado"], p["cita_verificada"], p["documento_id"]) == ("semilla", "aprobada", True, None)
        assert p["curso"] == curso
        assert {k: p[k] for k in ("tipo", "enunciado", "opciones", "correcta", "explicacion")} == {
            k: original[k] for k in ("tipo", "enunciado", "opciones", "correcta", "explicacion")
        }


def test_grupo_y_habilidad_salen_del_curso(preguntas):
    por_curso = {(p["curso"], p["grupo"], p["habilidad"]) for p in preguntas.values()}
    assert por_curso == {
        ("curso-alterado", "socioemocional", "manejo_conflicto"),
        ("curso-cuidarme", "socioemocional", "autocuidado"),
        ("curso-respuestas", "tecnica", "gestion_peticiones"),
        ("curso-discapacidad", "tecnica", "atencion_diferencial"),
        ("curso-pap", "socioemocional", "empatia"),
    }
    # La de contratos/ejemplos/pregunta_admin.json es la primera semilla.
    contrato = json.loads((cargar_preguntas.SCHEMAS.parent / "ejemplos" / "pregunta_admin.json").read_text(encoding="utf-8"))
    alterado = preguntas["alterado-p1"]
    assert {k: alterado[k] for k in ("tipo", "habilidad", "curso", "grupo", "correcta")} == {
        k: contrato[k] for k in ("tipo", "habilidad", "curso", "grupo", "correcta")
    }


def test_fuentes_del_manual_pasan_igual(preguntas):
    original = CURSOS["cursos"][0]["examen"][0]["fuentes"]
    assert preguntas["alterado-p1"]["fuentes"] == original


def test_las_demas_fuentes_pasan_como_otra_con_su_detalle(preguntas):
    reporte, modelo = preguntas["respuestas-p1"]["fuentes"]
    assert reporte == {
        "tipo": "otra",
        "referencia": "Reportes de gestión de peticiones de la Secretaría General, octubre a diciembre de 2025: "
        "139 respuestas con este motivo",
        "detalle": {
            "tipo_original": "reporte_peticiones",
            "criterio": "manejo_sistema",
            "motivo": "Se registra la respuesta en el sistema extemporáneamente",
            "respuestas": 139,
            "periodo": "octubre a diciembre de 2025",
            "archivo": "datos/indicadores/motivos_incumplimiento.csv",
        },
    }
    assert (modelo["tipo"], modelo["detalle"], modelo["pagina_pdf"]) == ("otra", {"tipo_original": "modelo_seguimiento"}, 12)
    assert modelo["texto"].startswith("Manejo del Sistema:")
    oms = preguntas["pap-p2"]["fuentes"][0]
    assert (oms["tipo"], oms["detalle"], oms["pagina"]) == ("otra", {"tipo_original": "guia_oms"}, 3)
    assert "texto" not in oms  # la OMS no se copia: se cuenta con palabras propias
    validar("fuente", oms)


def test_borradores_de_ejemplo():
    ejemplos = cargar_preguntas.borradores_de_ejemplo()
    assert [e["id"] for e in ejemplos] == ["ejemplo-borrador-1", "ejemplo-borrador-2", "ejemplo-borrador-3"]
    for e in ejemplos:
        validar("pregunta_admin", e)
        assert (e["estado"], e["origen"], e["documento_id"]) == ("borrador", "ia", cargar_preguntas.DOCUMENTO_EJEMPLO["id"])
        assert all(f["nota"].startswith("Dato de ejemplo") for f in e["fuentes"])
    # Dos citan la circular tal cual; la tercera no, así que queda sin cita.
    assert [e["cita_verificada"] for e in ejemplos] == [True, True, False]
    assert "ejemplo" in cargar_preguntas.DOCUMENTO_EJEMPLO["titulo"]


# Validación sin base ---------------------------------------------------------------------------------------------


def test_validar_no_se_conecta(monkeypatch, capsys):
    monkeypatch.setattr(cargar_preguntas, "cargar", lambda *a: pytest.fail("--validar no debe conectarse"))
    assert cargar_preguntas.main(["--validar", "--borradores-de-ejemplo"]) == 0
    salida = capsys.readouterr().out
    assert "✓ curso-alterado: 5 preguntas (socioemocional, manejo_conflicto)" in salida
    assert "✓ ejemplo-borrador-3: borrador de ejemplo (sin cita, a propósito)" in salida
    assert "Preguntas válidas: 28." in salida


def test_un_error_y_no_se_carga_nada(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cargar_preguntas, "cargar", lambda *a: pytest.fail("con errores no se carga"))
    datos = copy.deepcopy(CURSOS)
    datos["cursos"][0]["examen"][0]["correcta"] = 9  # fuera de las opciones
    datos["cursos"][1]["examen"][0]["id"] = "alterado-p2"  # repetido
    datos["cursos"][2]["habilidad"] = "Habilidades Raras"
    datos["cursos"][3]["id"] = "curso-nuevo"  # sin habilidad del motor
    datos["cursos"][4]["examen"][0]["fuentes"][0].pop("texto")  # del Manual sin cita
    assert cargar_preguntas.main(["--archivo", str(_escribir(tmp_path, datos))]) == 1
    salida = capsys.readouterr().out
    assert "✗ alterado-p1: correcta:" in salida
    assert "✗ alterado-p2: el id está repetido" in salida
    assert "✗ curso-respuestas: grupo de habilidades desconocido ('Habilidades Raras')" in salida
    assert "✗ curso-nuevo: falta su habilidad en HABILIDAD_POR_CURSO" in salida
    assert "✗ pap-p1: fuentes/0:" in salida
    assert "No se cargó ninguna pregunta." in salida


@pytest.mark.parametrize(
    ("contenido", "error"),
    [("{", "no es un JSON válido"), (json.dumps({"cursos": []}), "no trae preguntas"), (None, "no existe")],
)
def test_archivo_roto_vacio_o_inexistente(tmp_path, contenido, error):
    archivo = tmp_path / "cursos.json"
    if contenido is not None:
        archivo.write_text(contenido, encoding="utf-8")
    preguntas, errores = cargar_preguntas.leer(archivo)
    assert preguntas == [] and len(errores) == 1 and error in errores[0]


# Carga ----------------------------------------------------------------------------------------------------------


@pytest.fixture
def motor(monkeypatch):
    motor = motor_en_memoria()
    with Session(motor) as s:
        s.add(m.Perfil(**MARTA.model_dump(exclude={"entidad"})))
        s.commit()
    monkeypatch.setattr("app.db.sesion.motor", lambda: motor)
    return motor


def _filas(motor) -> dict[str, m.Pregunta]:
    with Session(motor) as s:
        return {p.id: p for p in s.scalars(select(m.Pregunta))}


def test_carga_las_25_aprobadas(motor, capsys):
    assert cargar_preguntas.main([]) == 0
    assert "Preguntas cargadas en la tabla preguntas: 25." in capsys.readouterr().out
    filas = _filas(motor)
    assert len(filas) == 25
    assert {(p.estado, p.origen, p.cita_verificada, p.dificultad_b) for p in filas.values()} == {("aprobada", "semilla", True, 0.0)}
    alterado = filas["alterado-p1"]
    assert (alterado.habilidad_id, alterado.curso, alterado.grupo) == ("manejo_conflicto", "curso-alterado", "socioemocional")
    with Session(motor) as s:
        assert s.scalar(select(func.count()).select_from(m.Documento)) == 0  # sin la opción, no hay ejemplos


def test_correrlo_dos_veces_no_cambia_nada(motor):
    assert cargar_preguntas.main([]) == 0
    antes = {i: (p.actualizada, p.enunciado) for i, p in _filas(motor).items()}
    assert cargar_preguntas.main([]) == 0
    assert {i: (p.actualizada, p.enunciado) for i, p in _filas(motor).items()} == antes


def test_actualiza_el_contenido_y_conserva_lo_del_admin_y_el_motor(motor, tmp_path):
    assert cargar_preguntas.main([]) == 0
    viejo = datetime(2026, 1, 1)
    with Session(motor) as s:  # un admin la descartó y el motor movió su dificultad
        s.execute(
            update(m.Pregunta)
            .where(m.Pregunta.id == "alterado-p1")
            .values(estado="descartada", dificultad_b=1.25, revisada_por=MARTA.id, actualizada=viejo)
        )
        s.execute(update(m.Pregunta).where(m.Pregunta.id == "alterado-p2").values(actualizada=viejo))
        s.commit()
    datos = copy.deepcopy(CURSOS)
    datos["cursos"][0]["examen"][0]["enunciado"] = "Un ciudadano le grita. ¿Qué le dice primero?"
    assert cargar_preguntas.main(["--archivo", str(_escribir(tmp_path, datos))]) == 0
    filas = _filas(motor)
    p1 = filas["alterado-p1"]
    assert p1.enunciado == "Un ciudadano le grita. ¿Qué le dice primero?"
    assert (p1.estado, p1.dificultad_b, p1.revisada_por) == ("descartada", 1.25, MARTA.id)
    assert p1.actualizada > viejo
    assert filas["alterado-p2"].actualizada == viejo  # no cambió: no se toca


def test_borradores_de_ejemplo_vuelven_a_borrador(motor, capsys):
    assert cargar_preguntas.main(["--borradores-de-ejemplo"]) == 0
    assert "Preguntas cargadas en la tabla preguntas: 28." in capsys.readouterr().out
    filas = _filas(motor)
    ejemplos = {i: p for i, p in filas.items() if i.startswith("ejemplo-")}
    assert {(p.estado, p.origen) for p in ejemplos.values()} == {("borrador", "ia")}
    assert ejemplos["ejemplo-borrador-3"].cita_verificada is False
    with Session(motor) as s:
        documento = s.get(m.Documento, ejemplos["ejemplo-borrador-1"].documento_id)
        assert (documento.titulo, documento.estado, documento.preguntas_generadas) == (
            cargar_preguntas.DOCUMENTO_EJEMPLO["titulo"], "listo", 3,
        )
        # En la demo alguien la aprobó.
        s.execute(update(m.Pregunta).where(m.Pregunta.id == "ejemplo-borrador-1").values(estado="aprobada", revisada_por=MARTA.id))
        s.commit()
    assert cargar_preguntas.main(["--borradores-de-ejemplo"]) == 0
    otra_vez = _filas(motor)
    assert (otra_vez["ejemplo-borrador-1"].estado, otra_vez["ejemplo-borrador-1"].revisada_por) == ("borrador", None)
    assert len(otra_vez) == 28
    with Session(motor) as s:
        assert s.scalar(select(func.count()).select_from(m.Documento)) == 1


def test_upsert_en_postgres(monkeypatch):
    """Forma del SQL en el dialecto de Supabase: ON CONFLICT por id, solo si algo cambió y sin tocar estado ni dificultad."""
    ejecutado: list[tuple[str, list[dict]]] = []

    class Conexion:
        dialect = postgresql.dialect()

        def execute(self, sentencia, filas):
            ejecutado.append((str(sentencia.compile(dialect=postgresql.dialect())), filas))

    class Motor:
        @contextmanager
        def begin(self):
            yield Conexion()

    monkeypatch.setattr("app.db.sesion.motor", lambda: Motor())
    assert cargar_preguntas.main(["--borradores-de-ejemplo"]) == 0
    (documento, _), (ejemplos, filas_ejemplo), (semillas, filas) = ejecutado
    assert "INSERT INTO documentos" in documento and "ON CONFLICT (id) DO UPDATE SET titulo = excluded.titulo" in documento
    assert "INSERT INTO preguntas" in semillas
    assert "ON CONFLICT (id) DO UPDATE SET tipo = excluded.tipo" in semillas
    assert "actualizada = now() WHERE preguntas.tipo IS DISTINCT FROM excluded.tipo OR" in semillas
    assert "preguntas.fuentes IS DISTINCT FROM excluded.fuentes" in semillas
    acciones = semillas.split("DO UPDATE SET")[1]
    assert "estado = excluded.estado" not in acciones and "dificultad_b =" not in acciones
    assert "estado = excluded.estado" in ejemplos.split("DO UPDATE SET")[1]
    assert len(filas) == 25 and len(filas_ejemplo) == 3
    assert filas[0]["habilidad_id"] == "manejo_conflicto" and "habilidad" not in filas[0]


# contenido/preguntas/ ---------------------------------------------------------------------------------------------

NUEVA = json.loads((cargar_preguntas.SCHEMAS.parent / "ejemplos" / "nueva_pregunta.json").read_text(encoding="utf-8"))
IMAGEN = json.loads((cargar_preguntas.SCHEMAS.parent / "ejemplos" / "imagen.json").read_text(encoding="utf-8"))


def _carpeta(tmp_path: Path, **archivos: object) -> Path:
    carpeta = tmp_path / "preguntas"
    carpeta.mkdir(exist_ok=True)
    for nombre, datos in archivos.items():
        contenido = datos if isinstance(datos, str) else json.dumps(datos, ensure_ascii=False)
        (carpeta / f"{nombre}.json").write_text(contenido, encoding="utf-8")
    return carpeta


# Un documento que solo está en la base (no es la circular de ejemplo del script).
DOC_BASE = UUID("7b1d2c3e-4f50-4a61-9b72-8c93d4e5f6a7")


def _doc(texto: str, documento_id=DOC_BASE) -> dict:
    return {"tipo": "documento", "referencia": "Circular, punto 2", "texto": texto, "documento_id": str(documento_id)}


CON_IMAGEN = {**NUEVA, "id": "ventanilla-p1", "imagen": IMAGEN, "curso": "curso-ventanilla"}
BORRADOR = {**NUEVA, "id": "ventanilla-p2", "estado": "borrador", "habilidad": "trabajo_equipo", "dificultad_b": 0.5}
BORRADOR.pop("grupo")  # el grupo no se escribe a mano: sale de la habilidad


def test_sin_carpeta_no_hay_nada_que_cargar(tmp_path):
    leido = cargar_preguntas.preguntas_de_contenido(tmp_path / "no-existe")
    assert (leido.preguntas, leido.errores, leido.por_archivo) == ([], [], {})
    assert cargar_preguntas.main(["--validar"]) == 0


def test_contenido_se_convierte_como_semilla(tmp_path):
    leido = cargar_preguntas.preguntas_de_contenido(_carpeta(tmp_path, ventanilla={"preguntas": [CON_IMAGEN, BORRADOR]}))
    assert leido.errores == [] and leido.por_archivo == {"ventanilla.json": 2}
    primera, segunda = leido.preguntas
    for p in leido.preguntas:
        validar("pregunta_admin", p)
        assert (p["origen"], p["cita_verificada"], p["documento_id"]) == ("semilla", True, None)
    assert (primera["estado"], primera["imagen"], primera["curso"], primera["dificultad_b"]) == ("aprobada", IMAGEN, "curso-ventanilla", 0.0)
    assert (segunda["estado"], segunda["imagen"], segunda["habilidad"], segunda["dificultad_b"]) == (
        "borrador", None, "trabajo_equipo", 0.5
    )
    assert (primera["grupo"], segunda["grupo"]) == ("socioemocional", "estrategica")
    assert cargar_preguntas.validar(leido.preguntas) == []


def test_la_habilidad_es_obligatoria_y_manda_sobre_el_grupo(tmp_path):
    """Cada pregunta trae una de las diez habilidades, y el grupo (si viene) es su dimensión."""
    carpeta = _carpeta(
        tmp_path,
        h={
            "preguntas": [
                {**NUEVA, "id": "h-p1", "habilidad": None},
                {k: v for k, v in NUEVA.items() if k != "habilidad"} | {"id": "h-p2"},
                {**NUEVA, "id": "h-p3", "habilidad": "paciencia"},
                {**NUEVA, "id": "h-p4", "grupo": "tecnica"},  # manejo_conflicto es socioemocional
            ]
        },
    )
    errores = cargar_preguntas.preguntas_de_contenido(carpeta).errores
    assert errores == [
        "h-p1: habilidad: None is not of type 'string'",
        "h-p2: (raíz): 'habilidad' is a required property",
        "h-p3: la habilidad «paciencia» no es una de las diez de la tabla habilidades",
        "h-p4: el grupo «tecnica» no es el de «manejo_conflicto» (socioemocional); quítalo o corrígelo",
    ]


def test_contenido_con_errores_no_carga_nada(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cargar_preguntas, "cargar", lambda *a: pytest.fail("con errores no se carga"))
    carpeta = _carpeta(
        tmp_path,
        a_roto="{",
        b_sin_lista={"otras": []},
        c={
            "preguntas": [
                {**NUEVA, "id": "Mal Id"},
                {k: v for k, v in NUEVA.items()},  # sin id
                {**NUEVA, "id": "c-p1", "origen": "manual"},  # nueva_pregunta no lo trae
                {**NUEVA, "id": "c-p2", "imagen": {"url": "http://x.ejemplo.test/a.webp", "alt": "x"}},
                {**NUEVA, "id": "c-p3", "fuentes": [_doc(CITA_INVENTADA, cargar_preguntas.DOCUMENTO_EJEMPLO["id"])]},
                {**NUEVA, "id": "repetida"},
            ]
        },
        d={"preguntas": [{**NUEVA, "id": "repetida"}]},
    )
    assert cargar_preguntas.main(["--carpeta", str(carpeta)]) == 1
    salida = capsys.readouterr().out
    assert "✗ a_roto.json: no es un JSON válido" in salida
    assert "✗ b_sin_lista.json: falta la lista «preguntas»" in salida
    assert "✗ c.json, pregunta 1: falta el id o no es como «alterado-p1»" in salida
    assert "✗ c.json, pregunta 2: falta el id" in salida
    assert "✗ c-p1: (raíz): Additional properties are not allowed ('origen' was unexpected)" in salida
    assert "✗ c-p2: imagen:" in salida
    assert f"✗ c-p3: {cargar_preguntas.SIN_CITA}" in salida  # cita la circular de ejemplo, pero no está en ella
    assert "✗ repetida: el id está repetido" in salida
    assert "No se cargó ninguna pregunta." in salida


def test_contenido_gana_sobre_cursos_con_el_mismo_id(tmp_path, capsys):
    alterado = {**NUEVA, "id": "alterado-p1", "imagen": IMAGEN, "curso": "curso-alterado"}
    carpeta = _carpeta(tmp_path, alterado={"preguntas": [alterado]})
    assert cargar_preguntas.main(["--validar", "--carpeta", str(carpeta)]) == 0
    salida = capsys.readouterr().out
    assert "✓ preguntas/alterado.json: 1 preguntas" in salida
    assert "↻ alterado-p1: se usa la de preguntas/, no la de cursos_ejemplo.json" in salida
    assert "Preguntas válidas: 25." in salida


def test_carga_contenido_con_imagen_e_idempotente(motor, tmp_path, capsys):
    carpeta = _carpeta(tmp_path, ventanilla={"preguntas": [CON_IMAGEN, BORRADOR]})
    assert cargar_preguntas.main(["--carpeta", str(carpeta)]) == 0
    assert "Preguntas cargadas en la tabla preguntas: 27." in capsys.readouterr().out
    filas = _filas(motor)
    assert (filas["ventanilla-p1"].imagen, filas["ventanilla-p1"].estado, filas["ventanilla-p1"].origen) == (IMAGEN, "aprobada", "semilla")
    assert (filas["ventanilla-p2"].imagen, filas["ventanilla-p2"].estado, filas["ventanilla-p2"].dificultad_b) == (None, "borrador", 0.5)
    antes = {i: p.actualizada for i, p in filas.items()}
    assert cargar_preguntas.main(["--carpeta", str(carpeta)]) == 0
    assert {i: p.actualizada for i, p in _filas(motor).items()} == antes
    # Quitar la imagen del archivo la quita de la base (NULL de SQL).
    _carpeta(tmp_path, ventanilla={"preguntas": [{**CON_IMAGEN, "imagen": None}, BORRADOR]})
    assert cargar_preguntas.main(["--carpeta", str(carpeta)]) == 0
    with Session(motor) as s:
        assert s.scalar(select(func.count()).select_from(m.Pregunta).where(m.Pregunta.imagen.is_(None))) == 27


def test_la_cita_de_un_documento_de_la_base_se_revisa_al_cargar(motor, tmp_path, capsys):
    with Session(motor) as s:
        s.add(m.Documento(id=DOC_BASE, titulo="Circular (dato de ejemplo)", texto=DOC_TEXTO))
        s.commit()
    buena = {**NUEVA, "id": "doc-p1", "fuentes": [_doc(CITA_BUENA)]}
    carpeta = _carpeta(tmp_path, doc={"preguntas": [buena]})
    assert cargar_preguntas.main(["--validar", "--carpeta", str(carpeta)]) == 0
    assert "· doc-p1: cita un documento de la base; su cita se revisa al cargar" in capsys.readouterr().out
    assert cargar_preguntas.main(["--carpeta", str(carpeta)]) == 0
    assert _filas(motor)["doc-p1"].cita_verificada is True

    # Aprobada con una cita que no está en el documento: no se carga nada.
    _carpeta(tmp_path, doc={"preguntas": [{**buena, "id": "doc-p2", "fuentes": [_doc(CITA_INVENTADA)]}]})
    assert cargar_preguntas.main(["--carpeta", str(carpeta)]) == 1
    assert f"✗ doc-p2: {cargar_preguntas.SIN_CITA}" in capsys.readouterr().out
    assert "doc-p2" not in _filas(motor)
    # En borrador sí entra, sin cita.
    _carpeta(tmp_path, doc={"preguntas": [{**buena, "id": "doc-p2", "estado": "borrador", "fuentes": [_doc(CITA_INVENTADA)]}]})
    assert cargar_preguntas.main(["--carpeta", str(carpeta)]) == 0
    assert (_filas(motor)["doc-p2"].estado, _filas(motor)["doc-p2"].cita_verificada) == ("borrador", False)


def test_si_la_base_rechaza_la_carga_no_queda_nada(motor, tmp_path, capsys):
    assert cargar_preguntas.main([]) == 0
    with Session(motor) as s:  # un admin la aprobó cuando su cita sí estaba
        s.add(m.Documento(id=DOC_BASE, titulo="Circular (dato de ejemplo)", texto=DOC_TEXTO))
        s.commit()
    buena = {**NUEVA, "id": "doc-p1", "fuentes": [_doc(CITA_BUENA)]}
    carpeta = _carpeta(tmp_path, doc={"preguntas": [buena]})
    assert cargar_preguntas.main(["--carpeta", str(carpeta)]) == 0
    # El archivo la vuelve borrador sin cita, pero en la base sigue aprobada: la base no lo deja.
    _carpeta(tmp_path, doc={"preguntas": [{**buena, "estado": "borrador", "fuentes": [_doc(CITA_INVENTADA)]}]})
    assert cargar_preguntas.main(["--carpeta", str(carpeta)]) == 1
    assert "✗ La base rechazó la carga:" in capsys.readouterr().out
    assert _filas(motor)["doc-p1"].fuentes == [_doc(CITA_BUENA)]


@pytest.mark.skipif(not CONTENIDO_REAL.is_dir(), reason="todavía no hay contenido/preguntas/")
def test_el_contenido_del_repo_es_valido():
    leido = cargar_preguntas.preguntas_de_contenido(CONTENIDO_REAL)
    assert leido.errores == []
    assert cargar_preguntas.validar(leido.preguntas) == []


@pytest.mark.skipif(not CONTENIDO_REAL.is_dir(), reason="todavía no hay contenido/preguntas/")
def test_carga_los_archivos_reales_25_mas_57(motor, capsys):
    """Los cursos de ejemplo (25) y contenido/preguntas/: manual.json (40), con_imagen.json (8) y estrategicas.json
    (9), en la base de prueba."""
    assert cargar_preguntas.main(["--carpeta", str(CONTENIDO_REAL)]) == 0
    salida = capsys.readouterr().out
    assert "✓ preguntas/manual.json: 40 preguntas" in salida
    assert "✓ preguntas/con_imagen.json: 8 preguntas" in salida
    assert "✓ preguntas/estrategicas.json: 9 preguntas" in salida
    assert "Preguntas cargadas en la tabla preguntas: 82." in salida
    filas = _filas(motor)
    assert len(filas) == 25 + 57
    de_cursos = {p["id"] for c in CURSOS["cursos"] for p in c["examen"]}
    contenido = [p for i, p in filas.items() if i not in de_cursos]
    assert len(contenido) == 57
    # Fuentes del Manual: la cita queda verificada; todas entran aprobadas y como semilla.
    assert {(p.origen, p.estado, p.cita_verificada) for p in filas.values()} == {("semilla", "aprobada", True)}
    assert sum(p.imagen is not None for p in contenido) == 8
    assert all(p.imagen["url"].startswith("/preguntas/") and p.imagen["alt"] for p in contenido if p.imagen)
    # Las diez habilidades tienen preguntas, y el grupo de cada una es la dimensión de su habilidad.
    assert {p.habilidad_id for p in filas.values()} == set(m.DIMENSION_DE_HABILIDAD)
    assert all(p.grupo == m.DIMENSION_DE_HABILIDAD[p.habilidad_id] for p in filas.values())
    assert sum(p.grupo == "estrategica" for p in contenido) == 12
    # Otra vez: no cambia nada.
    antes = {i: p.actualizada for i, p in filas.items()}
    assert cargar_preguntas.main(["--carpeta", str(CONTENIDO_REAL)]) == 0
    assert {i: p.actualizada for i, p in _filas(motor).items()} == antes

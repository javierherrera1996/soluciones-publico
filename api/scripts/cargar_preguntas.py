"""Carga las preguntas semilla en la tabla `preguntas` (HAC-24, SPEC §6 y §7).

Uso, desde api/ (con requirements-dev.txt, que trae jsonschema):

    .venv/bin/python scripts/cargar_preguntas.py --validar                 # solo valida; no se conecta a la base
    .venv/bin/python scripts/cargar_preguntas.py                           # valida y hace upsert (usa DATABASE_URL)
    .venv/bin/python scripts/cargar_preguntas.py --borradores-de-ejemplo   # además, 3 borradores de ejemplo
    .venv/bin/python scripts/cargar_preguntas.py --archivo otra/ruta.json --carpeta otra/carpeta

Dos fuentes, las dos con origen `semilla`:

1. `docs/contexto/datos/cursos_ejemplo.json`: el examen de cada curso pasa al formato `pregunta_admin` (SPEC §6).
   `curso` es el id del curso, la habilidad sale de `HABILIDAD_POR_CURSO` (y su dimensión tiene que ser el grupo de
   habilidades del curso), las fuentes `manual` pasan igual y
   las demás (`guia_oms`, `modelo_seguimiento`, `reporte_peticiones`) pasan como `otra`, con su tipo en
   `detalle.tipo_original` y sus campos sueltos en `detalle`. Entran aprobadas.
2. `contenido/preguntas/*.json`, si la carpeta existe: `{"preguntas": [{"id": "...", ...}]}`, donde cada
   elemento sin el `id` cumple `nueva_pregunta` (puede traer `imagen`). Entran con el `estado` que traigan
   (aprobada si no dicen). Si un id también está en cursos_ejemplo.json, gana el de `contenido/preguntas/`.

El grupo no se escribe a mano (SPEC §4, «Dos ejes»): es la dimensión de la habilidad (`DIMENSION_DE_HABILIDAD`, la
misma de la migración 0007). Toda pregunta trae una de las diez habilidades; si un archivo trae un `grupo` que no es
el de su habilidad, es un error. En la base, el disparador de la migración 0009 hace lo mismo.

`cita_verificada` se calcula con `fuentes_verificadas`, como en la API: las citas de un documento se buscan en la
tabla `documentos` (con `--validar`, solo se conoce la circular de ejemplo). Una pregunta aprobada sin la cita
verificada no se carga. Cada pregunta se valida contra contratos/schemas/pregunta_admin.schema.json. Si una
falla, no se carga nada. Todo va en una sola transacción, con upsert por id:
- Una pregunta nueva entra con su estado y con dificultad 0 (o la que traiga).
- Una que ya existe actualiza su contenido (imagen incluida) solo si cambió, y conserva su estado (un admin pudo
  descartarla), su dificultad (la mueve el motor, SPEC §8.2) y quién la creó y revisó. Correr el script dos
  veces no cambia nada.
- No borra ninguna: las respuestas de los usuarios apuntan a las preguntas.

`--borradores-de-ejemplo` agrega una circular inventada en `documentos` y 3 preguntas que «propuso la IA» a
partir de ella, en borrador, para mostrar el flujo de aprobar (D22). Están marcadas como dato de ejemplo. Dos
citan la circular tal cual; la tercera cita un texto que no está en ella, así que queda «sin cita» y no se
puede aprobar. Cada vez que se corre con esta opción, los 3 ejemplos vuelven a borrador.
"""

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

API = Path(__file__).resolve().parents[1]
RAIZ = API.parent
if str(API) not in sys.path:
    sys.path.insert(0, str(API))

from app.db.modelos import DIMENSION_DE_HABILIDAD  # noqa: E402
from app.preguntas.citas import fuentes_verificadas  # noqa: E402

SCHEMAS = RAIZ / "contratos" / "schemas"
CURSOS = RAIZ / "docs" / "contexto" / "datos" / "cursos_ejemplo.json"
CONTENIDO_PREGUNTAS = RAIZ / "contenido" / "preguntas"
PATRON_ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")  # el de `id` en pregunta_admin.schema.json

# Grupo de habilidades del curso (hojas del reto) -> `grupo` de la pregunta.
GRUPO_POR_HABILIDAD = {
    "Habilidades Técnicas": "tecnica",
    "Habilidades Socioemocionales": "socioemocional",
    "Habilidades Estratégicas": "estrategica",
}

# Curso -> habilidad del motor (una de las diez de la tabla `habilidades`, D1). Es una decisión del equipo; se
# cambia aquí. El protocolo III-2.7 (ciudadano alterado) entrena manejo de conflicto, el III-2.5 (primeros auxilios
# psicológicos) empatía y el de peticiones, gestión de peticiones. Cuidarme (III-2.6, sobrecarga emocional del
# servidor) entrena autocuidado, y discapacidad (III-1.10), atención diferencial. La dimensión de cada habilidad
# coincide con el grupo de habilidades del curso.
HABILIDAD_POR_CURSO = {
    "curso-alterado": "manejo_conflicto",
    "curso-cuidarme": "autocuidado",
    "curso-respuestas": "gestion_peticiones",
    "curso-discapacidad": "atencion_diferencial",
    "curso-pap": "empatia",
}

# Columnas que vienen del archivo. Si cambian, el upsert las actualiza; el resto lo cuida la base o el admin.
CONTENIDO = (
    "tipo", "enunciado", "opciones", "correcta", "explicacion", "fuentes",
    "origen", "grupo", "habilidad_id", "curso", "imagen", "documento_id", "cita_verificada",
)

# --- Borradores de ejemplo (dato de ejemplo: nada de esto es un documento de la Alcaldía) -----------------------

DOCUMENTO_EJEMPLO = {
    "id": "4d5e6f70-8192-4a3b-9c4d-5e6f7a8b9c0d",  # el mismo de contratos/ejemplos/pregunta_admin.ia.json
    "titulo": "Circular de horarios de atención (documento de ejemplo)",
    "texto": (
        "Dato de ejemplo. Esta circular es inventada: sirve para mostrar cómo la IA propone preguntas "
        "a partir de un documento.\n\n"
        "Circular de horarios de atención\n\n"
        "1. Los puntos de atención abren de lunes a viernes de 7:00 a. m. a 4:30 p. m. en jornada continua.\n"
        "2. Quien tome turno antes de la hora de cierre será atendido el mismo día.\n"
        "3. Fuera de ese horario, las peticiones se pueden radicar por el canal virtual.\n"
    ),
}
_NOTA = "Dato de ejemplo: pregunta inventada para mostrar cómo se aprueba una propuesta de la IA."
_REFERENCIA = "Circular de horarios de atención (documento de ejemplo), punto {}"


def _de_la_circular(punto: int, texto: str, nota: str = _NOTA) -> dict[str, Any]:
    return {
        "tipo": "documento",
        "referencia": _REFERENCIA.format(punto),
        "texto": texto,
        "documento_id": DOCUMENTO_EJEMPLO["id"],
        "nota": nota,
    }


BORRADORES_EJEMPLO: list[dict[str, Any]] = [
    {
        "id": "ejemplo-borrador-1",
        "tipo": "verdadero_falso",
        "enunciado": "Según la circular de ejemplo, los puntos de atención abren los sábados en la mañana.",
        "opciones": ["Verdadero", "Falso"],
        "correcta": 1,
        "explicacion": "La circular dice que los puntos abren de lunes a viernes, en jornada continua.",
        "fuentes": [
            _de_la_circular(1, "Los puntos de atención abren de lunes a viernes de 7:00 a. m. a 4:30 p. m. en jornada continua."),
        ],
        "grupo": "tecnica",
        "habilidad": "gestion_peticiones",
    },
    {
        "id": "ejemplo-borrador-2",
        "tipo": "opcion_multiple",
        "enunciado": "Una ciudadana toma turno a las 4:15 p. m. Según la circular de ejemplo, ¿qué le dice?",
        "opciones": [
            "Que vuelva mañana, porque ya casi cierran.",
            "Que hoy la atienden, porque tomó turno antes del cierre.",
            "Que radique su petición por el canal virtual.",
            "Que depende de cuánta gente haya en la fila.",
        ],
        "correcta": 1,
        "explicacion": "La circular dice que quien toma turno antes del cierre es atendido el mismo día.",
        "fuentes": [_de_la_circular(2, "Quien tome turno antes de la hora de cierre será atendido el mismo día.")],
        "grupo": "tecnica",
        "habilidad": "gestion_peticiones",
    },
    {
        # La IA «se inventó» la cita: el texto no está en la circular, así que queda sin cita y no se puede aprobar.
        "id": "ejemplo-borrador-3",
        "tipo": "opcion_multiple",
        "enunciado": "Según la circular de ejemplo, ¿cuánto dura como máximo la espera en un punto de atención?",
        "opciones": ["15 minutos", "30 minutos", "1 hora", "La circular no lo dice"],
        "correcta": 1,
        "explicacion": "La circular dice que la espera no supera los 30 minutos.",
        "fuentes": [
            _de_la_circular(
                2,
                "La espera en los puntos de atención no supera los 30 minutos.",
                "Dato de ejemplo: esta cita no está en el documento. Sirve para mostrar una pregunta «sin cita».",
            )
        ],
        "grupo": "tecnica",
        "habilidad": "gestion_peticiones",
    },
]


# --- Conversión ---------------------------------------------------------------------------------------------------


def _campos_de_fuente() -> set[str]:
    return set(json.loads((SCHEMAS / "fuente.schema.json").read_text(encoding="utf-8"))["properties"])


def fuente_de_curso(fuente: dict[str, Any], campos: set[str]) -> dict[str, Any]:
    """Una fuente de cursos_ejemplo.json en formato `fuente`. `manual` pasa igual; las demás pasan como `otra`,
    con su tipo original y los campos que `fuente` no tiene en `detalle`."""
    propias = {k: v for k, v in fuente.items() if k in campos and k not in ("tipo", "detalle")}
    sueltas = {k: v for k, v in fuente.items() if k not in campos}
    if fuente.get("tipo") == "manual":
        nueva, detalle = {"tipo": "manual", **propias}, sueltas
    else:
        nueva, detalle = {"tipo": "otra", **propias}, {"tipo_original": fuente.get("tipo"), **sueltas}
    if detalle:
        nueva["detalle"] = detalle
    return nueva


def _pregunta(base: dict[str, Any], **resto: Any) -> dict[str, Any]:
    """Formato `pregunta_admin`, con las fechas de ahora (solo para validar: en la base las pone `now()`)."""
    ahora = datetime.now(UTC).isoformat()
    return {
        "id": base["id"],
        "tipo": base["tipo"],
        "enunciado": base["enunciado"],
        "opciones": base["opciones"],
        "habilidad": base.get("habilidad"),
        "curso": base.get("curso"),
        "imagen": base.get("imagen"),
        "correcta": base["correcta"],
        "explicacion": base["explicacion"],
        "fuentes": base["fuentes"],
        "documento_id": None,
        "creada": ahora,
        "actualizada": ahora,
        "dificultad_b": 0.0,
        **resto,
    }


def preguntas_de_cursos(datos: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str]]:
    """Las preguntas del examen de cada curso en formato `pregunta_admin`, y los errores de conversión."""
    campos = _campos_de_fuente()
    preguntas: list[dict[str, Any]] = []
    errores: list[str] = []
    for curso in datos.get("cursos", []):
        curso_id = curso.get("id")
        grupo = GRUPO_POR_HABILIDAD.get(curso.get("habilidad"))
        if grupo is None:
            errores.append(f"{curso_id}: grupo de habilidades desconocido ({curso.get('habilidad')!r})")
            continue
        if curso_id not in HABILIDAD_POR_CURSO:
            errores.append(f"{curso_id}: falta su habilidad en HABILIDAD_POR_CURSO")
            continue
        habilidad = HABILIDAD_POR_CURSO[curso_id]
        if DIMENSION_DE_HABILIDAD.get(habilidad) != grupo:
            errores.append(f"{curso_id}: la habilidad «{habilidad}» no es del grupo del curso ({grupo})")
            continue
        for p in curso.get("examen", []):
            fuentes = [fuente_de_curso(f, campos) for f in p.get("fuentes", [])]
            base = {**p, "fuentes": fuentes, "curso": curso_id, "habilidad": habilidad}
            preguntas.append(
                _pregunta(
                    base,
                    estado="aprobada",
                    origen="semilla",
                    grupo=grupo,
                    cita_verificada=fuentes_verificadas(fuentes, lambda _id: None),
                )
            )
    return preguntas, errores


def _textos_sin_base(doc_id: str) -> str | None:
    """Sin conexión, el único documento que se conoce es la circular de ejemplo."""
    return DOCUMENTO_EJEMPLO["texto"] if doc_id == DOCUMENTO_EJEMPLO["id"] else None


@dataclass
class Contenido:
    """Lo leído de contenido/preguntas/."""

    preguntas: list[dict[str, Any]] = field(default_factory=list)
    errores: list[str] = field(default_factory=list)
    por_archivo: dict[str, int] = field(default_factory=dict)
    # Citan un documento que solo está en la base: su cita se revisa al cargar, no antes.
    cita_en_la_base: set[str] = field(default_factory=set)


def preguntas_de_contenido(carpeta: Path) -> Contenido:
    """Las preguntas de `carpeta/*.json` en formato `pregunta_admin`, con sus errores y cuántas trae cada archivo.
    Si la carpeta no existe, no hay nada que cargar (no es un error)."""
    leido = Contenido()
    if not carpeta.is_dir():
        return leido
    validador = _validador("nueva_pregunta")
    preguntas, errores, por_archivo = leido.preguntas, leido.errores, leido.por_archivo
    for archivo in sorted(carpeta.glob("*.json")):
        try:
            datos = json.loads(archivo.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            errores.append(f"{archivo.name}: no es un JSON válido ({e})")
            continue
        lista = datos.get("preguntas") if isinstance(datos, dict) else None
        if not isinstance(lista, list):
            errores.append(f"{archivo.name}: falta la lista «preguntas»")
            continue
        por_archivo[archivo.name] = 0
        for i, elemento in enumerate(lista):
            id_ = elemento.get("id") if isinstance(elemento, dict) else None
            if not isinstance(id_, str) or not PATRON_ID.match(id_) or len(id_) > 80:
                errores.append(f"{archivo.name}, pregunta {i + 1}: falta el id o no es como «alterado-p1»")
                continue
            cuerpo = {k: v for k, v in elemento.items() if k != "id"}
            fallas = sorted(validador.iter_errors(cuerpo), key=lambda f: [str(x) for x in f.path])
            if fallas:
                errores += [f"{id_}: {'/'.join(map(str, f.path)) or '(raíz)'}: {f.message}" for f in fallas]
                continue
            grupo, problema = grupo_de(cuerpo)
            if problema:
                errores.append(f"{id_}: {problema}")
                continue
            en_la_base = any(f["tipo"] == "documento" and _textos_sin_base(f["documento_id"]) is None for f in cuerpo["fuentes"])
            if en_la_base:
                leido.cita_en_la_base.add(id_)
            preguntas.append(
                _pregunta(
                    {**cuerpo, "id": id_},
                    estado=cuerpo.get("estado", "aprobada"),
                    origen="semilla",
                    grupo=grupo,
                    dificultad_b=float(cuerpo.get("dificultad_b", 0.0)),
                    # Si cita un documento que solo está en la base, por ahora se da por buena: `cargar` la
                    # recalcula con la tabla `documentos` antes de escribir, y si no está, no carga nada.
                    cita_verificada=en_la_base or fuentes_verificadas(cuerpo["fuentes"], _textos_sin_base),
                )
            )
            por_archivo[archivo.name] += 1
    return leido


def grupo_de(pregunta: dict[str, Any]) -> tuple[str | None, str | None]:
    """El grupo de una pregunta es la dimensión de su habilidad. Devuelve (grupo, None) o (None, el problema)."""
    habilidad = pregunta.get("habilidad")
    if habilidad not in DIMENSION_DE_HABILIDAD:
        return None, f"la habilidad «{habilidad}» no es una de las diez de la tabla habilidades"
    grupo = DIMENSION_DE_HABILIDAD[habilidad]
    if pregunta.get("grupo", grupo) != grupo:
        return None, f"el grupo «{pregunta['grupo']}» no es el de «{habilidad}» ({grupo}); quítalo o corrígelo"
    return grupo, None


def combinar(de_cursos: list[dict[str, Any]], de_contenido: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    """Las de los cursos y las de contenido/preguntas; si un id está en las dos, gana la de contenido/preguntas.
    Devuelve la lista y los ids reemplazados."""
    nuevas = {p["id"] for p in de_contenido}
    reemplazadas = sorted(p["id"] for p in de_cursos if p["id"] in nuevas)
    return [p for p in de_cursos if p["id"] not in nuevas] + de_contenido, reemplazadas


def borradores_de_ejemplo() -> list[dict[str, Any]]:
    """Las 3 propuestas «de la IA» sobre la circular de ejemplo, en borrador, con su cita calculada como la API."""
    textos = {DOCUMENTO_EJEMPLO["id"]: DOCUMENTO_EJEMPLO["texto"]}
    return [
        _pregunta(
            b,
            estado="borrador",
            origen="ia",
            grupo=DIMENSION_DE_HABILIDAD[b["habilidad"]],
            documento_id=DOCUMENTO_EJEMPLO["id"],
            cita_verificada=fuentes_verificadas(b["fuentes"], textos.get),
        )
        for b in BORRADORES_EJEMPLO
    ]


# --- Validación ---------------------------------------------------------------------------------------------------


def _validador(nombre: str = "pregunta_admin"):
    from jsonschema import Draft202012Validator
    from referencing import Registry, Resource

    schemas = [json.loads(r.read_text(encoding="utf-8")) for r in sorted(SCHEMAS.glob("*.schema.json"))]
    registro = Registry().with_resources((s["$id"], Resource.from_contents(s)) for s in schemas if "$id" in s)
    esquema = json.loads((SCHEMAS / f"{nombre}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(esquema, registry=registro, format_checker=Draft202012Validator.FORMAT_CHECKER)


SIN_CITA = "está aprobada pero su cita no aparece tal cual en su documento: corrige la cita o cárgala como borrador"


def validar(preguntas: list[dict[str, Any]]) -> list[str]:
    """Errores de cada pregunta contra `pregunta_admin`, más ids repetidos y aprobadas sin la cita verificada."""
    validador = _validador()
    errores: list[str] = []
    for p in preguntas:
        fallas = sorted(validador.iter_errors(p), key=lambda f: [str(x) for x in f.path])
        errores += [f"{p.get('id')}: {'/'.join(map(str, f.path)) or '(raíz)'}: {f.message}" for f in fallas]
        if p.get("estado") == "aprobada" and p.get("cita_verificada") is not True:
            errores.append(f"{p.get('id')}: {SIN_CITA}")
    repetidos = sorted(i for i, n in Counter(p.get("id") for p in preguntas).items() if n > 1)
    errores += [f"{i}: el id está repetido" for i in repetidos]
    return errores


def leer(archivo: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Preguntas del archivo de cursos ya convertidas y validadas, y la lista de errores. (Sin las de
    contenido/preguntas: esas las lee `preguntas_de_contenido`.)"""
    try:
        datos = json.loads(archivo.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return [], [f"{archivo.name}: no existe ({archivo})"]
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        return [], [f"{archivo.name}: no es un JSON válido ({e})"]
    preguntas, errores = preguntas_de_cursos(datos)
    if not preguntas and not errores:
        errores.append(f"{archivo.name}: no trae preguntas")
    return preguntas, errores + validar(preguntas)


# --- Carga --------------------------------------------------------------------------------------------------------


def _fila(p: dict[str, Any]) -> dict[str, Any]:
    """Columnas de la tabla `preguntas` (el contrato dice `habilidad`; la tabla, `habilidad_id`)."""
    fila = {
        "id": p["id"],
        **{c: p["habilidad" if c == "habilidad_id" else c] for c in CONTENIDO},
        "estado": p["estado"],
        "dificultad_b": p["dificultad_b"],
    }
    if fila["documento_id"] is not None:
        fila["documento_id"] = UUID(fila["documento_id"])
    return fila


def _upsert(conexion, filas: list[dict[str, Any]], tambien: tuple[str, ...] = ()) -> None:
    """Inserta las nuevas; en las que ya existen actualiza CONTENIDO (y `tambien`) solo si algo cambió."""
    from sqlalchemy import func, or_
    from sqlalchemy.dialects import postgresql, sqlite

    from app.db.modelos import Pregunta

    tabla = Pregunta.__table__
    insertar = sqlite.insert if conexion.dialect.name == "sqlite" else postgresql.insert  # sqlite: pruebas
    sentencia = insertar(tabla)
    columnas = (*CONTENIDO, *tambien)
    sentencia = sentencia.on_conflict_do_update(
        index_elements=["id"],
        set_={**{c: sentencia.excluded[c] for c in columnas}, "actualizada": func.now()},
        where=or_(*(tabla.c[c].is_distinct_from(sentencia.excluded[c]) for c in columnas)),
    )
    conexion.execute(sentencia, filas)


class CargaRechazada(Exception):
    """La carga no se hizo: nada quedó escrito. `errores` dice por qué."""

    def __init__(self, errores: list[str]):
        super().__init__("; ".join(errores))
        self.errores = errores


def _buscador_en_base(conexion):
    """Texto de un documento de la tabla `documentos` por su id (None si no está), como lo busca la API."""
    from sqlalchemy import select

    from app.db.modelos import Documento

    vistos: dict[str, str | None] = {}

    def buscar(doc_id: str) -> str | None:
        if doc_id not in vistos:
            try:
                uid = UUID(doc_id)
            except ValueError:
                vistos[doc_id] = None
            else:
                vistos[doc_id] = conexion.scalar(select(Documento.texto).where(Documento.id == uid))
        return vistos[doc_id]

    return buscar


def _citas_contra_la_base(conexion, preguntas: list[dict[str, Any]]) -> None:
    """Recalcula `cita_verificada` con los documentos de la base. Una aprobada que queda sin cita para todo."""
    buscar = _buscador_en_base(conexion)
    errores = []
    for p in preguntas:
        if any(f.get("tipo") == "documento" for f in p["fuentes"]):
            p["cita_verificada"] = fuentes_verificadas(p["fuentes"], buscar)
        if p["estado"] == "aprobada" and not p["cita_verificada"]:
            errores.append(f"{p['id']}: {SIN_CITA}")
    if errores:
        raise CargaRechazada(errores)


def cargar(preguntas: list[dict[str, Any]], ejemplos: list[dict[str, Any]] | None = None) -> int:
    """Upsert de las preguntas y, si vienen, de la circular y los borradores de ejemplo, en una sola transacción.
    Devuelve cuántas preguntas se escribieron o ya estaban al día. Si algo falla, no queda nada escrito
    (CargaRechazada o el error de la base)."""
    from sqlalchemy.dialects import postgresql, sqlite

    from app.db.modelos import Documento
    from app.db.sesion import motor

    preguntas = [dict(p) for p in preguntas]  # la cita se recalcula aquí: no se tocan las de quien llama
    with motor().begin() as conexion:
        if ejemplos:
            insertar = sqlite.insert if conexion.dialect.name == "sqlite" else postgresql.insert
            documento = insertar(Documento.__table__)
            documento = documento.on_conflict_do_update(
                index_elements=["id"],
                set_={"titulo": documento.excluded.titulo, "texto": documento.excluded.texto},
            )
            conexion.execute(
                documento,
                {**DOCUMENTO_EJEMPLO, "id": UUID(DOCUMENTO_EJEMPLO["id"]), "estado": "listo", "preguntas_generadas": len(ejemplos)},
            )
            # Los ejemplos vuelven a borrador cada vez: sirven para mostrar el flujo de aprobar.
            _upsert(conexion, [{**_fila(e), "revisada_por": None} for e in ejemplos], tambien=("estado", "revisada_por"))
        if preguntas:
            _citas_contra_la_base(conexion, preguntas)
            _upsert(conexion, [_fila(p) for p in preguntas])
    return len(preguntas) + len(ejemplos or [])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Valida las preguntas semilla (cursos de ejemplo y contenido/preguntas) y las carga en la tabla preguntas."
    )
    parser.add_argument("--validar", action="store_true", help="solo valida; no se conecta a la base")
    parser.add_argument("--archivo", type=Path, default=CURSOS, help=f"archivo de cursos (por defecto {CURSOS})")
    parser.add_argument(
        "--carpeta",
        type=Path,
        default=CONTENIDO_PREGUNTAS,
        help=f"carpeta con más preguntas en JSON (por defecto {CONTENIDO_PREGUNTAS}; si no existe, se salta)",
    )
    parser.add_argument(
        "--borradores-de-ejemplo",
        action="store_true",
        help="agrega una circular inventada y 3 preguntas de la IA en borrador (dato de ejemplo)",
    )
    args = parser.parse_args(argv)

    de_cursos, errores = leer(args.archivo)
    contenido = preguntas_de_contenido(args.carpeta)
    preguntas, reemplazadas = combinar(de_cursos, contenido.preguntas)
    errores += contenido.errores + validar(contenido.preguntas)
    ejemplos = borradores_de_ejemplo() if args.borradores_de_ejemplo else []
    errores += validar(ejemplos) if ejemplos else []
    if ejemplos:
        repetidos = {p["id"] for p in preguntas} & {e["id"] for e in ejemplos}
        errores += [f"{i}: el id de un ejemplo ya es de una semilla" for i in sorted(repetidos)]

    por_curso = Counter(p["curso"] for p in de_cursos)
    for curso, cuantas in por_curso.items():
        habilidad = HABILIDAD_POR_CURSO[curso]
        grupo = next(p["grupo"] for p in de_cursos if p["curso"] == curso)
        print(f"✓ {curso}: {cuantas} preguntas ({grupo}, {habilidad})")
    for archivo, cuantas in contenido.por_archivo.items():
        print(f"✓ {args.carpeta.name}/{archivo}: {cuantas} preguntas")
    for id_ in reemplazadas:
        print(f"↻ {id_}: se usa la de {args.carpeta.name}/, no la de {args.archivo.name}")
    for id_ in sorted(contenido.cita_en_la_base):
        print(f"· {id_}: cita un documento de la base; su cita se revisa al cargar")
    for e in ejemplos:
        print(f"✓ {e['id']}: borrador de ejemplo{'' if e['cita_verificada'] else ' (sin cita, a propósito)'}")
    for error in errores:
        print(f"✗ {error}")
    if errores:
        print(f"Errores: {len(errores)}. No se cargó ninguna pregunta.")
        return 1
    if args.validar:
        print(f"Preguntas válidas: {len(preguntas) + len(ejemplos)}.")
        return 0
    from sqlalchemy.exc import IntegrityError

    try:
        cargadas = cargar(preguntas, ejemplos)
    except CargaRechazada as e:
        for error in e.errores:
            print(f"✗ {error}")
        print(f"Errores: {len(e.errores)}. No se cargó ninguna pregunta.")
        return 1
    except IntegrityError as e:
        print(f"✗ La base rechazó la carga: {e.orig}")
        print("No se cargó ninguna pregunta.")
        return 1
    print(f"Preguntas cargadas en la tabla preguntas: {cargadas}.")
    if ejemplos:
        print(f"Circular de ejemplo guardada en la tabla documentos con id {DOCUMENTO_EJEMPLO['id']}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Las entradas del Manual que se le pasan a la IA del chat, buscadas por palabras clave.

`manual_indice.json` es una copia de `docs/contexto/datos/manual_indice.json`: en Vercel la API solo ve la carpeta
`api/`. `tests/test_chat.py` comprueba que las dos copias sean iguales.

La búsqueda es léxica y sin dependencias: cada palabra se pasa a minúsculas, sin tildes, y se le quita el plural y
la vocal final («sordas» y «sordo» → «sord»), con un tope de 7 letras («discapacidad» y «discapacitado» →
«discapa»). Cada entrada suma el peso (IDF) de las palabras de la pregunta que contiene: las del título valen el
triple. Las palabras que salen en casi todas las entradas («atención», «ciudadanía») pesan poco.
"""

from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

INDICE = Path(__file__).with_name("manual_indice.json")
MAXIMO, MINIMO = 5, 3
PESO_TITULO = 3.0
CORTE_RELATIVO = 0.35  # después de las 3 primeras, una entrada entra solo si tiene al menos el 35 % del puntaje mejor

_PALABRA = re.compile(r"[a-zñ0-9]+")
_VACIAS = frozenset(
    """a al algo alguien algun alguna alguno ante antes aqui asi aun cada como con contra cual cuales cuando de del
    desde donde dos el ella ellas ello ellos en entre era es esa ese eso esta este esto estoy fue hay hace hacer hago
    hasta la las le les lo los mas me mi mis mucho muy nada ni no nos o otra otro para pero poco por porque puede
    puedo que quien se sea segun ser si sin sobre son su sus tambien tan tengo tiene todo tu un una uno unos unas
    usted ya yo debo deberia debe""".split()
)


def _sin_tildes(texto: str) -> str:
    descompuesto = unicodedata.normalize("NFD", texto.casefold())
    return "".join(c for c in descompuesto if unicodedata.category(c) != "Mn" or c == "̃")


def raiz(palabra: str) -> str:
    """«Intérpretes» → «interpr»; «sorda» → «sord»; «embriaguez» y «embriagada» → «embriag»."""
    p = palabra
    if len(p) > 4 and p.endswith("es"):
        p = p[:-2]
    elif len(p) > 3 and p.endswith("s"):
        p = p[:-1]
    if len(p) > 3 and p[-1] in "aeo":
        p = p[:-1]
    return p[:7]


def raices(texto: str) -> list[str]:
    """Las raíces de las palabras con contenido de `texto` (sin palabras vacías ni de una o dos letras)."""
    limpio = unicodedata.normalize("NFC", _sin_tildes(texto))
    return [raiz(p) for p in _PALABRA.findall(limpio) if len(p) > 2 and p not in _VACIAS]


# Cómo se dice en la ventanilla → cómo lo dice el Manual. Se suma a la pregunta, no la reemplaza.
_SINONIMOS_CRUDOS = {
    "sordo": "discapacidad auditiva", "ciego": "discapacidad visual", "invidente": "discapacidad visual",
    "silla ruedas": "discapacidad física", "muleta": "discapacidad física",
    "borracho": "embriaguez", "tomado": "embriaguez", "ebrio": "embriaguez",
    "grita": "persona alterada", "gritando": "persona alterada", "grosero": "persona alterada",
    "agresivo": "persona alterada", "bravo": "persona alterada", "furioso": "persona alterada",
    "insulta": "persona alterada", "amenaza": "persona alterada riesgo",
    "llorando": "crisis emocional", "llora": "crisis emocional", "panico": "crisis emocional",
    "agotado": "sobrecarga emocional servidor", "cansado": "sobrecarga emocional servidor",
    "estresado": "sobrecarga emocional servidor", "quemado": "sobrecarga emocional servidor",
    "sistema": "caída canales tecnológicos", "plataforma": "caída canales tecnológicos",
    "internet": "caída canales tecnológicos", "cayo": "caída canales tecnológicos",
    "apagon": "emergencias internas", "incendio": "emergencias internas evacuación",
    "temblor": "emergencias internas evacuación", "evacuar": "emergencias internas evacuación",
    "fila": "congestión usuarios turno", "mucha gente": "congestión usuarios",
    "murio": "fallecimiento", "muerto": "fallecimiento", "desmayo": "enfermedades aparición súbita",
    "infarto": "enfermedades aparición súbita", "convulsion": "enfermedades aparición súbita",
    "embarazada": "gestantes lactantes", "bebe": "lactantes", "nino": "niñas niños adolescentes",
    "menor": "niñas niños adolescentes", "abuelo": "personas mayores", "anciano": "personas mayores",
    "venezolano": "población migrante", "extranjero": "población migrante",
    "indigena": "comunidad étnica", "afro": "comunidad étnica", "gitano": "comunidad étnica",
    "trans": "sectores sociales LGBTI", "gay": "sectores sociales LGBTI", "lgbti": "sectores sociales LGBTI",
    "perro": "animales compañía", "mascota": "animales compañía", "policia": "fuerza pública",
    "soldado": "fuerza pública", "desplazado": "víctimas conflicto armado", "golpeada": "violencia contra mujer",
    "maltrato": "violencia contra mujer", "habitante calle": "habitante de calle", "escolta": "protección personal",
    "competencia": "no competencia entidad traslado", "otra entidad": "no competencia entidad traslado",
    "radicar": "radicado petición", "queja": "petición radicado", "reclamo": "petición radicado",
}
SINONIMOS: dict[tuple[str, ...], list[str]] = {tuple(raices(k)): raices(v) for k, v in _SINONIMOS_CRUDOS.items()}


def raices_de_consulta(texto: str) -> set[str]:
    """Las raíces de la pregunta y las de cómo lo dice el Manual (`SINONIMOS`)."""
    propias = raices(texto)
    extra: list[str] = []
    for clave, valor in SINONIMOS.items():
        if all(r in propias for r in clave):
            extra += valor
    return set(propias) | set(extra)


@dataclass(frozen=True)
class CitaManual:
    texto: str
    capitulo: str
    pagina: int  # la página impresa: se reinicia en cada capítulo


@dataclass(frozen=True)
class EntradaManual:
    id: str
    titulo: str
    resumen: str  # redacción del equipo, no del Manual: ayuda a la IA, pero no se cita
    citas: tuple[CitaManual, ...]
    raices_titulo: frozenset[str]
    raices_cuerpo: frozenset[str]


class IndiceManual:
    def __init__(self, entradas: Iterable[dict[str, Any]]):
        self.entradas: dict[str, EntradaManual] = {}
        for e in entradas:
            caso = e.get("caso_practico") or {}
            resumen = " ".join(x for x in (e.get("resumen"), caso.get("resumen")) if x)
            citas = tuple(CitaManual(c["texto"], c["capitulo"], int(c["impresa"])) for c in e["citas"])
            cuerpo = " ".join([resumen, *(c.texto for c in citas)])
            self.entradas[e["id"]] = EntradaManual(
                id=e["id"], titulo=e["titulo"], resumen=resumen, citas=citas,
                raices_titulo=frozenset(raices(e["titulo"])), raices_cuerpo=frozenset(raices(cuerpo)),
            )
        frecuencia = Counter(r for e in self.entradas.values() for r in e.raices_titulo | e.raices_cuerpo)
        n = len(self.entradas)
        self._idf = {r: math.log(1 + n / f) for r, f in frecuencia.items()}

    def buscar(self, texto: str, maximo: int = MAXIMO, minimo: int = MINIMO) -> list[EntradaManual]:
        """Las entradas más parecidas a `texto` (de `minimo` a `maximo`), de la más a la menos parecida. Solo las
        que comparten alguna palabra: si no hay ninguna, la lista sale vacía."""
        consulta = raices_de_consulta(texto)
        puntajes: list[tuple[float, str]] = []
        for e in self.entradas.values():
            puntaje = sum(
                self._idf.get(r, 0.0) * (PESO_TITULO if r in e.raices_titulo else 1.0)
                for r in consulta
                if r in e.raices_titulo or r in e.raices_cuerpo
            )
            if puntaje > 0:
                puntajes.append((puntaje, e.id))
        puntajes.sort(key=lambda p: (-p[0], p[1]))
        if not puntajes:
            return []
        mejor = puntajes[0][0]
        elegidas = [i for k, (p, i) in enumerate(puntajes[:maximo]) if k < minimo or p >= mejor * CORTE_RELATIVO]
        return [self.entradas[i] for i in elegidas]


@lru_cache(maxsize=1)
def indice_manual() -> IndiceManual:
    datos = json.loads(INDICE.read_text(encoding="utf-8"))
    return IndiceManual(datos["entradas"])

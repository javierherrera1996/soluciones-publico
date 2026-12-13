"""Revisa que un documento no traiga datos personales antes de guardarlo (HAC-27, LEEME_PRIMERO, reglas 1 y 8).

Al modelo de lenguaje no le llegan datos personales. Por eso, al subir un documento, la API lo rechaza con
VALIDACION si encuentra algo que parezca un correo, un teléfono o un número de cédula. Es una revisión por
patrones: prefiere rechazar de más (también un correo o un teléfono institucional) que dejar pasar un dato.
No mira nombres propios: el aviso de la pantalla pide no subirlos.
"""

import re
from dataclasses import dataclass

_CORREO = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")

# Celular (3xx) o fijo con indicativo (60x), con o sin +57 y separadores: «310 555 0101», «(601) 555-0101».
_TELEFONO = re.compile(
    r"(?<![\w.,])(?:\+?\s?57[\s.-]?)?\(?(?:3\d{2}|60\d)\)?[\s.-]?\d{3}[\s.-]?\d{4}(?![\d])"
)

# Un número que sigue a una palabra de documento de identidad: «cédula 52.123.456», «C.C. 1020304050».
_CEDULA_CON_PALABRA = re.compile(
    r"(?:\bc[ée]dula\b|\bc\.\s?c\.?|\bcc\b|\bdocumento de identidad\b|\bn[úu]mero de documento\b"
    r"|\bidentificad[oa] con\b|\bidentificaci[óo]n\b)"
    r"[^\d\n]{0,15}(\d[\d.\s]{4,14}\d)",
    re.IGNORECASE,
)

# Un número suelto con forma de cédula: 1.020.304.050, 52.123.456 o de 7 a 10 cifras seguidas.
_NUMERO_LARGO = re.compile(r"(?<![\w.,])(?:\d{1,3}(?:\.\d{3}){2,3}|\d{7,10})(?![\w]|[.,]\d)")

# Lo que no es de una persona: plata («$ 1.300.000», «1.300.000 pesos») o el NIT de una entidad.
_ANTES_NO_PERSONAL = re.compile(r"(?:\$\s?|\bnit\b[^\d\n]{0,6}|\bcop\s?)$", re.IGNORECASE)
_DESPUES_NO_PERSONAL = re.compile(r"^\s?(?:pesos|cop|millones|de pesos|smmlv|smlmv)\b", re.IGNORECASE)


@dataclass(frozen=True)
class DatoPersonal:
    clase: str  # «un correo», «un teléfono» o «un número de cédula»
    muestra: str  # el comienzo del dato, tapado: «la***»


def _tapar(valor: str) -> str:
    """Las dos primeras letras o cifras y «***»: «(601) 555…» → «60***»."""
    return re.sub(r"[\W_]", "", valor)[:2] + "***"


def _es_plata_o_nit(texto: str, inicio: int, fin: int) -> bool:
    antes = texto[max(0, inicio - 12) : inicio]
    despues = texto[fin : fin + 15]
    return bool(_ANTES_NO_PERSONAL.search(antes) or _DESPUES_NO_PERSONAL.search(despues))


def buscar_dato_personal(texto: str) -> DatoPersonal | None:
    """El primer dato personal que parezca haber en `texto`, o None si no hay."""
    if m := _CORREO.search(texto):
        return DatoPersonal("un correo", _tapar(m.group()))
    if m := _TELEFONO.search(texto):
        return DatoPersonal("un teléfono", _tapar(m.group()))
    if m := _CEDULA_CON_PALABRA.search(texto):
        return DatoPersonal("un número de cédula", _tapar(m.group(1)))
    for m in _NUMERO_LARGO.finditer(texto):
        if not _es_plata_o_nit(texto, m.start(), m.end()):
            return DatoPersonal("un número de cédula", _tapar(m.group()))
    return None


def mensaje_dato_personal(dato: DatoPersonal) -> str:
    """Qué decirle a quien sube el documento, sin repetir el dato completo."""
    return (
        f"Parece que el texto trae {dato.clase} («{dato.muestra}»). No subas documentos con datos personales: "
        "quítalo y vuelve a intentarlo. Si es un dato de la entidad, quítalo igual: la IA no lo necesita."
    )

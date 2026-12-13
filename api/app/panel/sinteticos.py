"""Actividad de aprendizaje de los jugadores sintéticos de la demo, para el panel (HAC-44).

Los jugadores sintéticos (`servidores.sintetico`, los siembra `api/scripts/sembrar_sinteticos.py`) no tienen perfil
ni eventos. Su práctica y su dominio se derivan de su id, sin escribir nada: el mismo id da siempre la misma
historia, y la historia avanza con el reloj (lo de hoy aparece a medida que pasa el día). El panel los suma a las
personas reales solo con el aviso «Datos sintéticos de demostración» y se pueden excluir con `?sinteticos=excluir`.

Cada jugador tiene una constancia (cuántos días practica), una aptitud y una fecha en que empezó, hasta 9 semanas
atrás. Un día que practica hace el calentamiento y el reto de la sesión, a veces el bonus y a veces una pausa
activa, y responde algunas preguntas del Manual; de vez en cuando una es un repaso (1, 3, 7 o 90 días).

`satisfaccion()` arma las respuestas de la encuesta de satisfacción laboral que siembra
`api/scripts/sembrar_satisfaccion.py` (esas sí quedan en la base, solo para servidores sintéticos).
"""

import hashlib
import math
import random
from datetime import date, datetime, timedelta

from app.gamificacion.encuesta import DIAS_ENTRE_ENCUESTAS, RespuestaEncuesta
from app.gamificacion.reglas import PAUSA_ACTIVA, Actividad, es_practica, inicio_del_dia
from app.motor.bkt import P_MAXIMA, UMBRAL_DOMINIO, para_guardar
from app.practica.racha import hoy_en_bogota

DIAS_DE_HISTORIA = 63  # 9 semanas
HABILIDADES = (
    "protocolos_atencion", "atencion_diferencial", "gestion_peticiones", "lenguaje_claro",
    "empatia", "manejo_conflicto", "autocuidado",
    "orientacion_ciudadania", "trabajo_equipo", "adaptacion_aprendizaje",
)
# Qué tan difícil es cada habilidad para los jugadores sintéticos (más alto, menos dominio). Inventado para la demo.
DIFICULTAD = {
    "protocolos_atencion": 0.0, "atencion_diferencial": 0.15, "gestion_peticiones": 0.05, "lenguaje_claro": 0.3,
    "empatia": -0.15, "manejo_conflicto": 0.2, "autocuidado": 0.1,
    "orientacion_ciudadania": 0.35, "trabajo_equipo": 0.0, "adaptacion_aprendizaje": 0.25,
}
# Juegos de cada momento y lo que entrenan (como los declaran los juegos al terminar).
CALENTAMIENTO = (
    ("pregunta_manual", ()),
    ("que_le_falto", ("protocolos_atencion", "gestion_peticiones")),
    ("la_fila", ("atencion_diferencial",)),
)
RETO = (
    ("termometro", ("empatia", "manejo_conflicto")),
    ("conversacion", ("empatia", "lenguaje_claro", "orientacion_ciudadania")),
    ("traducelo_claro", ("lenguaje_claro",)),
)
BONUS = (*CALENTAMIENTO, ("termometro", ("empatia", "manejo_conflicto")))
REPASOS = (1, 3, 7)


def _hash(*partes: object) -> int:
    return int.from_bytes(hashlib.sha256(":".join(map(str, partes)).encode()).digest()[:8], "big")


def _rng(*partes: object) -> random.Random:
    return random.Random(_hash(*partes))


class PerfilSintetico:
    def __init__(self, clave: str):
        rng = _rng("perfil", clave)
        self.clave = clave
        self.constancia = rng.uniform(0.15, 0.9)
        self.aptitud = rng.gauss(0, 1)
        self.dias_desde_inicio = rng.randint(7, DIAS_DE_HISTORIA)
        # Tres de cada diez dejan de practicar en algún momento (el uso activo no es del 100 %).
        self.deja_tras = rng.randint(5, 45) if rng.random() < 0.3 else None


def _elegir(rng: random.Random, opciones):
    return opciones[rng.randrange(len(opciones))]


def actividades(clave: str, ahora: datetime) -> list[Actividad]:
    """La práctica de un jugador sintético en las últimas 9 semanas, hasta `ahora`."""
    perfil = PerfilSintetico(clave)
    hoy = hoy_en_bogota(ahora)
    desde = hoy - timedelta(days=min(perfil.dias_desde_inicio, DIAS_DE_HISTORIA))
    acierta = 1 / (1 + math.exp(-(0.6 + 0.5 * perfil.aptitud)))  # 0,4 a 0,9 según aptitud
    salida: list[Actividad] = []
    dia = desde
    fin = hoy if perfil.deja_tras is None else min(hoy, desde + timedelta(days=perfil.deja_tras))
    while dia <= fin:
        salida += _dia(clave, dia, perfil, acierta, ahora)
        dia += timedelta(days=1)
    return salida


def _dia(clave: str, dia: date, perfil: PerfilSintetico, acierta: float, ahora: datetime) -> list[Actividad]:
    rng = _rng("dia", clave, dia)
    prob = perfil.constancia * (1.0 if dia.weekday() < 5 else 0.25)
    if rng.random() >= prob:
        return []
    momento = inicio_del_dia(dia) + timedelta(hours=rng.uniform(7, 18))
    salida: list[Actividad] = []

    def agregar(a: Actividad) -> None:
        if a.creado <= ahora:
            salida.append(a)

    def juego(nombre: str, momento_sesion: str, habilidades: tuple[str, ...]) -> None:
        nonlocal momento
        if nombre == "pregunta_manual":
            for _ in range(rng.randint(2, 4)):
                h = _elegir(rng, HABILIDADES[:6])
                repaso = None
                r = rng.random()
                if r < 0.03:
                    repaso = 90
                elif r < 0.15:
                    repaso = _elegir(rng, REPASOS)
                momento += timedelta(seconds=20)
                agregar(Actividad("pregunta", momento, acierto=rng.random() < acierta, habilidades=(h,),
                                  repaso_dias=repaso))
            habilidades = ("protocolos_atencion",)
        momento += timedelta(minutes=1)
        agregar(Actividad("juego", momento, juego=nombre, momento=momento_sesion, habilidades=habilidades))

    juego(*_con_momento(_elegir(rng, CALENTAMIENTO), "calentamiento"))
    juego(*_con_momento(_elegir(rng, RETO), "reto"))
    if rng.random() < 0.5:
        juego(*_con_momento(_elegir(rng, BONUS), "bonus"))
    if rng.random() < 0.15:
        momento += timedelta(minutes=2)
        agregar(Actividad("juego", momento, juego=PAUSA_ACTIVA, habilidades=("autocuidado",)))
    return salida


def _con_momento(opcion: tuple[str, tuple[str, ...]], momento: str) -> tuple[str, str, tuple[str, ...]]:
    return opcion[0], momento, opcion[1]


def dominio(clave: str) -> dict[str, tuple[float, int]]:
    """P(L) e intentos por habilidad. Más práctica y más aptitud, más dominio; cada habilidad tiene su dificultad."""
    perfil = PerfilSintetico(clave)
    rng = _rng("dominio", clave)
    practica = perfil.constancia * perfil.dias_desde_inicio  # días de práctica esperados
    salida: dict[str, tuple[float, int]] = {}
    for h in HABILIDADES:
        intentos = max(0, int(round(practica * rng.uniform(0.2, 0.8))))
        if intentos == 0:
            continue
        x = 0.9 * perfil.aptitud + 4.2 * (1 - math.exp(-intentos / 12)) - 1.1 - 2 * DIFICULTAD[h] + rng.gauss(0, 0.4)
        salida[h] = (min(para_guardar(1 / (1 + math.exp(-x))), P_MAXIMA), intentos)
    return salida


def logro(clave: str, actividades_: list[Actividad]) -> date | None:
    """El día de su primer logro (dominar una habilidad), si lo tiene: cuando llevaba el 40 % de sus días de práctica."""
    if not any(p >= UMBRAL_DOMINIO for p, _ in dominio(clave).values()):
        return None
    dias = sorted({a.dia for a in actividades_ if es_practica(a)})
    return dias[int(len(dias) * 0.4)] if len(dias) >= 5 else None


def _nota(rng: random.Random, base: float) -> int | None:
    if rng.random() < 0.06:  # ítem saltado
        return None
    return min(5, max(1, round(base + rng.gauss(0, 0.6))))


def satisfaccion(clave: str, ahora: datetime) -> list[RespuestaEncuesta]:
    """Encuestas de un jugador sintético: tras su primer día de práctica y cada 4 semanas. Quien practica con más
    constancia mejora un poco más (coherente con su historia). A veces deja la encuesta para después."""
    perfil = PerfilSintetico(clave)
    dias = sorted({a.dia for a in actividades(clave, ahora) if es_practica(a)})
    if not dias:
        return []
    rng = _rng("satisfaccion", clave)
    base = 3.0 + 0.35 * perfil.aptitud + rng.gauss(0, 0.3)
    mejora_por_ronda = 0.6 * perfil.constancia - 0.05  # de +0,04 a +0,49 por cada 4 semanas
    salida: list[RespuestaEncuesta] = []
    dia, ronda = dias[0], 0
    hoy = hoy_en_bogota(ahora)
    ultimo = dias[-1] + timedelta(days=DIAS_ENTRE_ENCUESTAS)  # quien dejó de practicar ya no la ve
    while dia <= min(hoy, ultimo):
        creado = inicio_del_dia(dia) + timedelta(hours=rng.uniform(8, 17))
        if creado > ahora:
            break
        if rng.random() < 0.1:
            salida.append(RespuestaEncuesta(creado, omitida=True))
        else:
            nivel = base + mejora_por_ronda * ronda
            notas = [_nota(rng, nivel + d) for d in (-0.2, 0.1, 0.0)]
            if all(n is None for n in notas):
                notas[2] = min(5, max(1, round(nivel)))
            salida.append(RespuestaEncuesta(creado, *notas))
        dia += timedelta(days=DIAS_ENTRE_ENCUESTAS)
        ronda += 1
    return salida


def entidad_para(clave: str, entidades: list[str]) -> str | None:
    """Para un jugador sintético sin entidad: una de las entidades de la base, fija por su id."""
    return entidades[_hash("entidad", clave) % len(entidades)] if entidades else None

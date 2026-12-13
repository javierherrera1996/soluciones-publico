"""Reglas del hábito (SPEC §7 y §7.1): funciones puras, sin base ni reloj. Los días se cuentan en hora de Bogotá.

**De dónde sale la actividad.** De lo que ya guardan los demás, sin que nadie llame aquí:

- `juego_completado` (eventos): `{"juego", "momento", "aciertos", "total", "habilidades"}`.
- `respuesta_pregunta` (eventos): una pregunta cerrada respondida, con `correcta`.
- `fichas_confianza` (eventos): fichas ganadas en los juegos de confianza (`{"fichas": n}`).
- Los casos del sprint 1 autoevaluados (`respuestas.autoevaluacion` no nula).

**XP.**

- 10 por juego completado y 10 por caso autoevaluado; el doble si el juego fue el `bonus` de la sesión.
- 5 por pregunta cerrada acertada.
- Pausa activa: 5, una vez al día (no se califica; más pausas el mismo día no suman).
- Bonus de racha: desde el segundo día seguido, la primera práctica del día suma 5 por cada día de racha
  después del primero, hasta 20.
- Fichas de confianza: 1 XP por ficha, **solo** en `xp_total`; nunca en la XP de la semana (la liga) ni en la de hoy.
- Los juegos de medición (`dictador`, `ultimatum`, `confianza`, `bienes_publicos`) no dan XP ni cuentan para la
  racha ni la meta: quedan fuera del motor y de la liga (PRD, «Tipos de juego»).

**Racha** (SPEC §7): sube 1 por cada día seguido con al menos un reto (juego que se califica, pregunta o caso). La
pausa activa no cuenta: no es un reto. Se ve en 0 si la última práctica fue anteayer o antes.

**Meta diaria:** completar los tres momentos de la sesión de hoy (calentamiento, reto y bonus).

**Nivel:** el nivel n empieza en 25 × n × (n − 1) XP: 0, 50, 150, 300, 500, 750…
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Literal

from app.practica.racha import ZONA_BOGOTA, hoy_en_bogota

UN_DIA = timedelta(days=1)

XP_JUEGO = 10
XP_CASO = 10
XP_PREGUNTA_ACERTADA = 5
XP_PAUSA = 5
FACTOR_BONUS = 2
XP_RACHA_POR_DIA = 5
XP_RACHA_MAXIMO = 20
XP_POR_FICHA = 1
XP_NIVEL = 25  # el nivel n empieza en XP_NIVEL × n × (n − 1)

Momento = Literal["calentamiento", "reto", "bonus"]
MOMENTOS: tuple[Momento, ...] = ("calentamiento", "reto", "bonus")
PAUSA_ACTIVA = "pausa_activa"
JUEGOS_MEDICION = frozenset({"dictador", "ultimatum", "confianza", "bienes_publicos"})

TipoJuego = Literal["rapido", "decidir", "producir", "pausa", "medicion"]

# Catálogo de juegos (brief común, «Dos ejes»): id → (nombre, tipo). Lo usan la liga y el panel para mostrar nombres.
JUEGOS: dict[str, tuple[str, TipoJuego]] = {
    "pregunta_manual": ("Pregunta del Manual", "rapido"),
    "que_le_falto": ("¿Qué le faltó?", "rapido"),
    "la_fila": ("La fila", "rapido"),
    "termometro": ("Termómetro", "decidir"),
    "conversacion": ("Conversación con el ciudadano", "producir"),
    "traducelo_claro": ("Tradúcelo claro", "producir"),
    PAUSA_ACTIVA: ("Pausa activa", "pausa"),
    "dictador": ("Dictador", "medicion"),
    "ultimatum": ("Ultimátum", "medicion"),
    "confianza": ("Confianza", "medicion"),
    "bienes_publicos": ("Bienes públicos", "medicion"),
}

TipoActividad = Literal["juego", "pregunta", "caso", "fichas"]


@dataclass(frozen=True)
class Actividad:
    """Una cosa que hizo la persona, venga de donde venga. `creado` siempre trae zona horaria."""

    tipo: TipoActividad
    creado: datetime
    juego: str | None = None
    momento: str | None = None
    acierto: bool | None = None  # solo preguntas
    fichas: int = 0  # solo fichas de confianza
    habilidades: tuple[str, ...] = ()
    repaso_dias: int | None = None  # solo preguntas: 1, 3, 7 o 90 si fue un repaso vencido (SPEC §8.3)

    @property
    def dia(self) -> date:
        return hoy_en_bogota(self.creado)


def es_practica(a: Actividad) -> bool:
    """Lo que cuenta para la racha y para «personas activas»: un juego que se califica, una pregunta o un caso."""
    if a.tipo in ("pregunta", "caso"):
        return True
    return a.tipo == "juego" and a.juego not in JUEGOS_MEDICION and a.juego != PAUSA_ACTIVA


def es_juego_de_sesion(a: Actividad) -> bool:
    """Un juego que cuenta para la meta diaria: cualquiera menos los de medición, con su momento."""
    return a.tipo == "juego" and a.juego not in JUEGOS_MEDICION and a.momento in MOMENTOS


# Días y semanas ----------------------------------------------------------------------------------


def semana_de(dia: date) -> date:
    """El lunes de la semana de `dia`. La semana de la liga empieza el lunes a las 00:00 de Bogotá (SPEC §7)."""
    return dia - timedelta(days=dia.weekday())


def inicio_del_dia(dia: date) -> datetime:
    """Las 00:00 de ese día en Bogotá, como instante con zona."""
    return datetime.combine(dia, time(0), tzinfo=ZONA_BOGOTA)


def rachas_por_dia(dias: Iterable[date]) -> dict[date, int]:
    """Para cada día con práctica, cuántos días seguidos lleva (contando ese)."""
    rachas: dict[date, int] = {}
    for d in sorted(set(dias)):
        rachas[d] = rachas.get(d - UN_DIA, 0) + 1
    return rachas


@dataclass(frozen=True)
class Racha:
    dias: int  # la que se ve hoy (0 si la última práctica fue anteayer o antes)
    practico_hoy: bool
    record: int  # la más larga
    guardada: int  # la que termina en la última práctica (para la tabla `juego`)
    ultima_practica: date | None


def racha(actividades: Iterable[Actividad], hoy: date) -> Racha:
    """La racha de SPEC §7 a partir de los días con práctica. Un día futuro (relojes distintos) cuenta como hoy."""
    dias = {min(a.dia, hoy) for a in actividades if es_practica(a)}
    if not dias:
        return Racha(0, False, 0, 0, None)
    por_dia = rachas_por_dia(dias)
    ultima = max(dias)
    visible = por_dia[ultima] if ultima >= hoy - UN_DIA else 0
    return Racha(visible, ultima == hoy, max(por_dia.values()), por_dia[ultima], ultima)


# XP ------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Puntos:
    """XP de una actividad. `en_liga` dice si cuenta para la semana y para hoy (las fichas no)."""

    xp: int
    en_liga: bool
    motivo: str


def puntos_base(a: Actividad) -> Puntos:
    """XP de una actividad sin el bonus de racha ni el tope de pausas (ver `xp_por_actividad`)."""
    if a.tipo == "fichas":
        return Puntos(max(a.fichas, 0) * XP_POR_FICHA, False, "fichas")
    if a.tipo == "pregunta":
        return Puntos(XP_PREGUNTA_ACERTADA if a.acierto else 0, True, "pregunta")
    if a.tipo == "caso":
        return Puntos(XP_CASO, True, "caso")
    if a.juego in JUEGOS_MEDICION:
        return Puntos(0, False, "medicion")
    if a.juego == PAUSA_ACTIVA:
        return Puntos(XP_PAUSA, True, "pausa")
    factor = FACTOR_BONUS if a.momento == "bonus" else 1
    return Puntos(XP_JUEGO * factor, True, "bonus" if factor > 1 else "juego")


def bonus_racha(dias_seguidos: int) -> int:
    """Desde el segundo día seguido: 5 por cada día después del primero, hasta 20."""
    return min(max(dias_seguidos - 1, 0) * XP_RACHA_POR_DIA, XP_RACHA_MAXIMO)


def xp_por_actividad(actividades: Iterable[Actividad]) -> list[tuple[Actividad, int, bool]]:
    """Cada actividad con su XP (incluido el bonus de racha) y si cuenta para la liga, en orden de tiempo.

    El bonus de racha va en la primera práctica de cada día. La pausa activa suma solo la primera del día."""
    ordenadas = sorted(actividades, key=lambda a: a.creado)
    rachas = rachas_por_dia(a.dia for a in ordenadas if es_practica(a))
    con_bonus: set[date] = set()
    con_pausa: set[date] = set()
    salida: list[tuple[Actividad, int, bool]] = []
    for a in ordenadas:
        p = puntos_base(a)
        xp = p.xp
        if p.motivo == "pausa":
            if a.dia in con_pausa:
                xp = 0
            con_pausa.add(a.dia)
        if es_practica(a) and a.dia not in con_bonus:
            con_bonus.add(a.dia)
            xp += bonus_racha(rachas.get(a.dia, 1))
        salida.append((a, xp, p.en_liga))
    return salida


@dataclass(frozen=True)
class ResumenXP:
    total: int
    semana: int
    hoy: int


def resumen_xp(actividades: Iterable[Actividad], hoy: date) -> ResumenXP:
    """XP total (con fichas), de la semana (lunes a domingo, sin fichas) y de hoy (sin fichas)."""
    lunes = semana_de(hoy)
    total = semana = de_hoy = 0
    for a, xp, en_liga in xp_por_actividad(actividades):
        total += xp
        if en_liga and lunes <= a.dia <= hoy:
            semana += xp
            if a.dia == hoy:
                de_hoy += xp
    return ResumenXP(total, semana, de_hoy)


def xp_semana_de(actividades: Iterable[Actividad], semana: date) -> int:
    """La XP de liga de una semana completa (lunes a domingo). Las actividades pueden traer días de antes: sirven
    para calcular el bonus de racha."""
    fin = semana + timedelta(days=6)
    return sum(xp for a, xp, en_liga in xp_por_actividad(actividades) if en_liga and semana <= a.dia <= fin)


# Meta diaria y nivel ------------------------------------------------------------------------------------


@dataclass(frozen=True)
class MetaDiaria:
    hechos: tuple[Momento, ...]  # en el orden de MOMENTOS

    @property
    def cumplida(self) -> bool:
        return len(self.hechos) == len(MOMENTOS)


def meta_diaria(actividades: Iterable[Actividad], hoy: date) -> MetaDiaria:
    """Qué momentos de la sesión de hoy ya completó la persona (un juego con ese `momento`, hoy)."""
    hechos = {a.momento for a in actividades if es_juego_de_sesion(a) and a.dia == hoy}
    return MetaDiaria(tuple(m for m in MOMENTOS if m in hechos))


def umbral_nivel(n: int) -> int:
    """XP con que empieza el nivel n (n ≥ 1)."""
    return XP_NIVEL * n * (n - 1)


@dataclass(frozen=True)
class Nivel:
    numero: int
    xp_desde: int
    xp_hasta: int  # donde empieza el siguiente


def nivel(xp_total: int) -> Nivel:
    n = 1
    while umbral_nivel(n + 1) <= xp_total:
        n += 1
    return Nivel(n, umbral_nivel(n), umbral_nivel(n + 1))


@dataclass(frozen=True)
class EstadoHabito:
    """Todo lo que la persona ve de su hábito, calculado de una vez."""

    xp: ResumenXP
    racha: Racha
    meta: MetaDiaria
    nivel: Nivel


def estado_habito(actividades: Iterable[Actividad], hoy: date) -> EstadoHabito:
    lista = list(actividades)
    xp = resumen_xp(lista, hoy)
    return EstadoHabito(xp, racha(lista, hoy), meta_diaria(lista, hoy), nivel(xp.total))


# De las filas de la base a actividades ----------------------------------------------------------------

EVENTO_JUEGO = "juego_completado"
EVENTO_PREGUNTA = "respuesta_pregunta"
EVENTO_FICHAS = "fichas_confianza"
TIPOS_EVENTO = (EVENTO_JUEGO, EVENTO_PREGUNTA, EVENTO_FICHAS)


def _entero(valor: object) -> int | None:
    if isinstance(valor, bool):
        return None
    if isinstance(valor, int):
        return valor
    if isinstance(valor, float) and valor.is_integer():
        return int(valor)
    return None


def actividad_de_evento(tipo: str, datos: object, creado: datetime) -> Actividad | None:
    """Una fila de `eventos` como actividad, o None si no es de las que cuentan o viene mal formada.
    Se lee con cuidado: los eventos los escriben otros equipos y un dato raro no debe tumbar la XP."""
    d = datos if isinstance(datos, dict) else {}
    if tipo == EVENTO_JUEGO:
        juego = d.get("juego")
        if not isinstance(juego, str) or not juego:
            return None
        momento = d.get("momento") if d.get("momento") in MOMENTOS else None
        habilidades = tuple(h for h in d.get("habilidades") or () if isinstance(h, str)) if isinstance(
            d.get("habilidades"), list) else ()
        return Actividad("juego", creado, juego=juego, momento=momento, habilidades=habilidades)
    if tipo == EVENTO_PREGUNTA:
        habilidad = d.get("habilidad_id")
        return Actividad(
            "pregunta",
            creado,
            acierto=d.get("correcta") is True,
            habilidades=(habilidad,) if isinstance(habilidad, str) else (),
            repaso_dias=_entero(d.get("repaso_dias")),
        )
    if tipo == EVENTO_FICHAS:
        fichas = _entero(d.get("fichas"))
        return Actividad("fichas", creado, fichas=fichas) if fichas and fichas > 0 else None
    return None

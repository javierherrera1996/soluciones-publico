"""Agregados del panel de aprendizaje (HAC-44): funciones puras, sin base ni reloj.

Regla de privacidad (brief común y PRD): **toda cifra sale de 10 personas o más**. Un grupo más pequeño trae
`pequeno = True` y sus cifras en None. Nunca se devuelve nada de una persona.

- **Uso:** personas con práctica en cada una de las últimas 8 semanas; uso activo mensual (personas con práctica en
  los últimos 30 días sobre las registradas, el indicador oficial); hábito (practicaron 3 días o más en los últimos
  7) y racha media entre quienes tienen racha. «Práctica» es un juego que se califica, una pregunta o un caso
  (`reglas.es_practica`): la pausa y los juegos de medición no cuentan.
- **Práctica semanal por entidad:** personas, activas en los últimos 7 días, prácticas en esos días, prácticas por
  persona activa y la habilidad con menor P(L) promedio (solo entre las que tienen 10 personas o más en la entidad).
- **Dominio por habilidad:** entre quienes la han practicado (`intentos > 0`): P(L) promedio y porcentaje con 0,95
  o más. **Por dimensión:** el avance de una dimensión es el promedio de P(L) de sus habilidades (SPEC «Dos
  ejes»), con P(L0) = 0,30 en las que la persona no ha practicado; entre quienes practicaron alguna.
- **Recordación:** respuestas a preguntas de repaso (`repaso_dias`): porcentaje de aciertos en el de 90 días
  («Recordación a 3 meses») y en los de 1, 3 y 7.
- **Juegos más jugados:** partidas y personas en los últimos 30 días, de más a menos. Los de medición no salen.
- **Indicadores oficiales del reto** (`indicadores`): uso activo mensual, recordación a 3 meses, cuidadores
  recurrentes (definición propuesta) y satisfacción laboral antes y después. Ver SPEC §7.1.
"""

import statistics
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from app.gamificacion.encuesta import RespuestaEncuesta, antes_y_despues
from app.gamificacion.reglas import JUEGOS, JUEGOS_MEDICION, Actividad, es_practica, rachas_por_dia, semana_de
from app.motor.bkt import P_L0, UMBRAL_DOMINIO
from app.panel.esquemas import (
    DominioGrupo,
    EntidadPanel,
    HabilidadPanel,
    IndicadorOficial,
    JuegoPanel,
    RepasoPanel,
    Uso,
    UsoMensual,
    UsoSemana,
)
from app.practica.racha import hoy_en_bogota

MINIMO_GRUPO = 10
SEMANAS_DE_USO = 8
DIAS_MES = 30
DIAS_SEMANA = 7
DIAS_HABITO = 3
REPASOS = (1, 3, 7, 90)
DIAS_RECORDACION = 90
SIN_ENTIDAD = "Sin entidad"
NOMBRES_DIMENSION = {"tecnica": "Técnicas", "socioemocional": "Socioemocionales", "estrategica": "Estratégicas"}


@dataclass(frozen=True)
class Persona:
    clave: str  # id del servidor; nunca sale del panel
    entidad: str | None
    sintetico: bool


@dataclass(frozen=True)
class HabilidadInfo:
    id: str
    nombre: str
    dimension: str


Dominios = Mapping[str, Mapping[str, tuple[float, int]]]  # persona → habilidad → (P(L), intentos)


def es_pequeno(n: int) -> bool:
    return n < MINIMO_GRUPO


def _pct(parte: int, total: int) -> float:
    return round(100 * parte / total, 1) if total else 0.0


def _dias_de_practica(actividades: Iterable[Actividad]) -> set[date]:
    return {a.dia for a in actividades if es_practica(a)}


# Uso ------------------------------------------------------------------------------------------------------


def uso(personas: list[Persona], actividades: Mapping[str, list[Actividad]], hoy: date) -> Uso:
    dias = {p.clave: _dias_de_practica(actividades.get(p.clave, [])) for p in personas}
    lunes = semana_de(hoy)
    semanas = []
    for i in range(SEMANAS_DE_USO - 1, -1, -1):
        inicio = lunes - timedelta(weeks=i)
        fin = inicio + timedelta(days=6)
        activas = sum(1 for d in dias.values() if any(inicio <= x <= fin for x in d))
        semanas.append(UsoSemana(semana=inicio, personas_activas=None if es_pequeno(activas) else activas,
                                 pequeno=es_pequeno(activas)))

    total = len(personas)
    desde_mes, desde_semana = hoy - timedelta(days=DIAS_MES - 1), hoy - timedelta(days=DIAS_SEMANA - 1)
    activas_mes = sum(1 for d in dias.values() if any(desde_mes <= x <= hoy for x in d))
    con_habito = sum(1 for d in dias.values() if sum(1 for x in d if desde_semana <= x <= hoy) >= DIAS_HABITO)
    rachas = []
    for d in dias.values():
        if not d:
            continue
        por_dia = rachas_por_dia(d)
        ultima = max(d)
        if ultima >= hoy - timedelta(days=1):
            rachas.append(por_dia[ultima])
    pequeno = es_pequeno(total)
    mensual = UsoMensual(
        personas=None if pequeno else total,
        personas_activas=None if pequeno else activas_mes,
        porcentaje=None if pequeno else _pct(activas_mes, total),
        habito_pct=None if pequeno else _pct(con_habito, total),
        racha_media=None if pequeno or es_pequeno(len(rachas)) else round(statistics.fmean(rachas), 1),
        pequeno=pequeno,
    )
    return Uso(semanas=semanas, activo_mensual=mensual)


# Dominio ----------------------------------------------------------------------------------------------------


def _grupo_dominio(id_: str, nombre: str, valores: list[float]) -> DominioGrupo:
    n = len(valores)
    if es_pequeno(n):
        return DominioGrupo(id=id_, nombre=nombre, personas=None, p_dominio=None, dominadas_pct=None, pequeno=True)
    dominadas = sum(1 for v in valores if v >= UMBRAL_DOMINIO)
    return DominioGrupo(id=id_, nombre=nombre, personas=n, p_dominio=round(statistics.fmean(valores), 3),
                        dominadas_pct=_pct(dominadas, n), pequeno=False)


def dominio_por_habilidad(
    personas: list[Persona], dominios: Dominios, habilidades: list[HabilidadInfo]
) -> list[HabilidadPanel]:
    salida = []
    for h in habilidades:
        valores = [dominios[p.clave][h.id][0] for p in personas
                   if h.id in dominios.get(p.clave, {}) and dominios[p.clave][h.id][1] > 0]
        g = _grupo_dominio(h.id, h.nombre, valores)
        salida.append(HabilidadPanel(**g.model_dump(), dimension=h.dimension))
    return salida


def dominio_por_dimension(
    personas: list[Persona], dominios: Dominios, habilidades: list[HabilidadInfo]
) -> list[DominioGrupo]:
    por_dimension: dict[str, list[str]] = defaultdict(list)
    for h in habilidades:
        por_dimension[h.dimension].append(h.id)
    salida = []
    for dimension in NOMBRES_DIMENSION:
        ids = por_dimension.get(dimension, [])
        valores = []
        for p in personas:
            propio = dominios.get(p.clave, {})
            if ids and any(propio.get(h, (P_L0, 0))[1] > 0 for h in ids):
                valores.append(statistics.fmean(propio.get(h, (P_L0, 0))[0] for h in ids))
        salida.append(_grupo_dominio(dimension, NOMBRES_DIMENSION[dimension], valores))
    return salida


# Entidades --------------------------------------------------------------------------------------------------


def por_entidad(
    personas: list[Persona],
    actividades: Mapping[str, list[Actividad]],
    dominios: Dominios,
    habilidades: list[HabilidadInfo],
    hoy: date,
) -> list[EntidadPanel]:
    grupos: dict[str, list[Persona]] = defaultdict(list)
    for p in personas:
        grupos[p.entidad or SIN_ENTIDAD].append(p)
    desde = hoy - timedelta(days=DIAS_SEMANA - 1)
    nombres = {h.id: h.nombre for h in habilidades}
    salida = []
    for entidad in sorted(grupos, key=lambda e: (e == SIN_ENTIDAD, e)):
        miembros = grupos[entidad]
        if es_pequeno(len(miembros)):
            salida.append(EntidadPanel(entidad=entidad, personas=None, activas_semana=None, practicas_semana=None,
                                       practicas_por_persona=None, habilidad_mas_debil=None, pequeno=True))
            continue
        practicas = {p.clave: sum(1 for a in actividades.get(p.clave, []) if es_practica(a) and desde <= a.dia <= hoy)
                     for p in miembros}
        activas = sum(1 for n in practicas.values() if n > 0)
        total = sum(practicas.values())
        debiles = [g for g in dominio_por_habilidad(miembros, dominios, habilidades) if not g.pequeno]
        mas_debil = min(debiles, key=lambda g: (g.p_dominio, g.id)) if debiles else None
        salida.append(EntidadPanel(
            entidad=entidad,
            personas=len(miembros),
            activas_semana=activas,
            practicas_semana=total,
            practicas_por_persona=round(total / activas, 1) if activas else 0.0,
            habilidad_mas_debil=nombres.get(mas_debil.id) if mas_debil else None,
            pequeno=False,
        ))
    return salida


# Recordación y juegos -------------------------------------------------------------------------------------------


def repasos(personas: list[Persona], actividades: Mapping[str, list[Actividad]]) -> list[RepasoPanel]:
    salida = []
    for dias in REPASOS:
        respuestas, aciertos, quienes = 0, 0, set()
        for p in personas:
            for a in actividades.get(p.clave, []):
                if a.tipo == "pregunta" and a.repaso_dias == dias:
                    respuestas += 1
                    aciertos += bool(a.acierto)
                    quienes.add(p.clave)
        pequeno = es_pequeno(len(quienes))
        salida.append(RepasoPanel(
            dias=dias,
            respuestas=None if pequeno else respuestas,
            personas=None if pequeno else len(quienes),
            aciertos_pct=None if pequeno else _pct(aciertos, respuestas),
            pequeno=pequeno,
        ))
    return salida


def juegos(personas: list[Persona], actividades: Mapping[str, list[Actividad]], hoy: date) -> list[JuegoPanel]:
    desde = hoy - timedelta(days=DIAS_MES - 1)
    partidas: Counter[str] = Counter()
    quienes: dict[str, set[str]] = defaultdict(set)
    for p in personas:
        for a in actividades.get(p.clave, []):
            if a.tipo == "juego" and a.juego and a.juego not in JUEGOS_MEDICION and desde <= a.dia <= hoy:
                partidas[a.juego] += 1
                quienes[a.juego].add(p.clave)
    salida = []
    for juego, n in sorted(partidas.items(), key=lambda par: (-par[1], par[0])):
        nombre, tipo = JUEGOS.get(juego, (juego, "rapido"))
        pequeno = es_pequeno(len(quienes[juego]))
        salida.append(JuegoPanel(juego=juego, nombre=nombre, tipo=tipo, partidas=None if pequeno else n,
                                 personas=None if pequeno else len(quienes[juego]), pequeno=pequeno))
    # Los grupos pequeños al final: no tienen cifra con que ordenarlos.
    return sorted(salida, key=lambda j: j.pequeno)


# Indicadores oficiales del reto ----------------------------------------------------------------------------------

SEMANAS_RECURRENCIA = 4
NOTA_RECURRENTES = "Definición propuesta, por acordar con la Secretaría."


def _estado(grupo: list[Persona]) -> str:
    if not grupo:
        return "pendiente"
    return "sinteticos" if any(p.sintetico for p in grupo) else "dato_real"


def _indicador(
    id_: str, nombre: str, grupo: list[Persona], valor: float | None, unidad: str, denominador_texto: str,
    periodo: str, definicion: str, nota: str | None = None, detalle: str | None = None,
) -> IndicadorOficial:
    """Sin nadie a quien medir: «pendiente». Con menos de 10: grupo pequeño, sin cifras."""
    n = len(grupo)
    pequeno = 0 < n < MINIMO_GRUPO
    oculto = pequeno or n == 0
    return IndicadorOficial(
        id=id_, nombre=nombre, unidad=unidad, periodo=periodo, estado=_estado(grupo), pequeno=pequeno,
        definicion=definicion, nota=nota,
        valor=None if oculto else valor,
        denominador=None if pequeno else n,
        denominador_texto="menos de 10 personas" if pequeno else denominador_texto,
        detalle=None if oculto else detalle,
    )


def es_recurrente(logro: date, dias: set[date]) -> bool:
    """Practicó al menos un día en cada una de las 4 semanas siguientes al logro."""
    return all(
        any(logro + timedelta(days=7 * s + d) in dias for d in range(1, 8)) for s in range(SEMANAS_RECURRENCIA)
    )


def indicadores(
    personas: list[Persona],
    actividades: Mapping[str, list[Actividad]],
    logros: Mapping[str, date],
    encuestas: Mapping[str, list[RespuestaEncuesta]],
    hoy: date,
) -> list[IndicadorOficial]:
    dias = {p.clave: _dias_de_practica(actividades.get(p.clave, [])) for p in personas}
    desde_mes = hoy - timedelta(days=DIAS_MES - 1)

    # 1. Uso activo mensual: personas habilitadas que practicaron al menos una vez en los últimos 30 días.
    activas = [p for p in personas if any(desde_mes <= d <= hoy for d in dias[p.clave])]
    uso_ = _indicador(
        "uso_activo_mensual", "Uso activo mensual", personas,
        _pct(len(activas), len(personas)), "porcentaje",
        f"{len(activas)} de {len(personas)} personas habilitadas", "Últimos 30 días",
        "Porcentaje de personas habilitadas (con perfil de usuario) que practicaron al menos una vez en los últimos "
        "30 días.",
    )

    # 2. Recordación a 3 meses: aciertos en los repasos de 90 días.
    respuestas = [(p, a) for p in personas for a in actividades.get(p.clave, [])
                  if a.tipo == "pregunta" and a.repaso_dias == DIAS_RECORDACION]
    quienes = list({p.clave: p for p, _ in respuestas}.values())
    aciertos = sum(1 for _, a in respuestas if a.acierto)
    recordacion = _indicador(
        "recordacion_3_meses", "Recordación a 3 meses", quienes,
        _pct(aciertos, len(respuestas)), "porcentaje",
        f"{len(respuestas)} repasos de {len(quienes)} personas", "Repasos de 90 días, desde el inicio",
        "Porcentaje de aciertos en las preguntas de repaso que vuelven 90 días después de dominar la habilidad.",
    )

    # 3. Cuidadores recurrentes (definición propuesta): tras un logro, siguieron practicando 4 semanas.
    corte = hoy - timedelta(days=7 * SEMANAS_RECURRENCIA)
    cohorte = [p for p in personas if p.clave in logros and logros[p.clave] <= corte]
    recurrentes = [p for p in cohorte if es_recurrente(logros[p.clave], dias[p.clave])]
    recurrentes_ = _indicador(
        "cuidadores_recurrentes", "Cuidadores recurrentes", cohorte,
        _pct(len(recurrentes), len(cohorte)), "porcentaje",
        f"{len(recurrentes)} de {len(cohorte)} personas con un logro previo",
        "Logros alcanzados hasta hace 4 semanas",
        "Porcentaje de quienes alcanzaron un logro previo (alguna habilidad con P(L) de 0,95 o más) y siguieron "
        "practicando: al menos un día en cada una de las 4 semanas siguientes.",
        nota=NOTA_RECURRENTES,
    )

    # 4. Satisfacción laboral: variación entre la primera respuesta y la última.
    pares = {p.clave: antes_y_despues(encuestas.get(p.clave, [])) for p in personas}
    con_par = [p for p in personas if pares[p.clave] is not None]
    antes = [pares[p.clave][0] for p in con_par]  # type: ignore[index]
    despues = [pares[p.clave][1] for p in con_par]  # type: ignore[index]
    variacion = round(statistics.fmean(despues) - statistics.fmean(antes), 2) if con_par else None
    mejoraron = sum(1 for a, d in zip(antes, despues, strict=True) if d > a)
    satisfaccion = _indicador(
        "satisfaccion_laboral", "Satisfacción laboral, antes y después", con_par,
        variacion, "puntos",
        f"{len(con_par)} personas que respondieron antes y después", "Primera respuesta contra la última",
        "Variación del promedio de 3 ítems (escala de 1 a 5) entre la primera encuesta y la última. Encuesta "
        "voluntaria: al terminar la primera sesión y luego cada 4 semanas.",
        detalle=(f"Antes {statistics.fmean(antes):.2f} · después {statistics.fmean(despues):.2f} · "
                 f"mejoró el {_pct(mejoraron, len(con_par))} %").replace(".", ",") if con_par else None,
    )
    return [uso_, recordacion, recurrentes_, satisfaccion]


def hoy_de(ahora: datetime) -> date:
    return hoy_en_bogota(ahora)

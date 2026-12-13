"""Siembra 200 jugadores sintéticos para el panel de confianza e impacto (HAC-33 a HAC-36, SPEC §8.5).

Uso, desde api/:

    .venv/bin/python scripts/sembrar_sinteticos.py --url sqlite:///sinteticos.db --crear-tablas   # prueba local
    .venv/bin/python scripts/sembrar_sinteticos.py --produccion          # contra DATABASE_URL (no local)
    .venv/bin/python scripts/sembrar_sinteticos.py --produccion --borrar # quita los sintéticos y nada más

Es idempotente: cada vez borra los sintéticos que haya (`servidores.sintetico = true` y todo lo suyo) y los
vuelve a crear con la misma semilla. Nunca toca a una persona real. Contra una base que no es local exige
`--produccion`, para no sembrar en Supabase por error.

Qué crea (todo marcado como sintético; los alias son «Jugador sintético 001», …):
- 200 `servidores` con `sintetico = true`, repartidos por igual en las entidades de la tabla (las 5 de la
  semilla) y en los canales (ventanilla 50 %, teléfono 25 %, digital 25 %), con su consentimiento.
- Z (`pop_up_asignado`) al 50 %: exactamente la mitad, al azar.
- `inicios_practica` durante 8 semanas después de la base. Cada persona empieza a practicar en promedio
  `PRACTICA_SEMANAL` (3) veces por semana, más si es motivada (u) y según su entidad y canal, con tope de 6 por
  semana (la sesión es diaria). A quien le tocó la invitación y le hace caso (75 %: cumplimiento imperfecto) la
  práctica se le multiplica por e^0,7 ≈ 2; el otro 25 % la ignora. Un 6 % casi no practica. Sin invitación se entra
  por el botón (`boton_normal`); con ella, el 60 % de los inicios de quien cumple llega por el pop-up (`popup_random`).
- La práctica completada (D) en `eventos`: no todo inicio termina. Cada persona completa en promedio el 75 % de lo
  que empieza (más si es motivada). Una sesión completa es un juego (45 %: un evento `juego_completado`) o una
  ronda de 1 a 3 preguntas (un evento `respuesta_pregunta` por pregunta). Los sintéticos no tienen perfil, así que
  sus eventos van con `perfil_id` nulo y `datos = {"servidor_id": ..., "sintetico": true}`; quien cuente los
  indicadores oficiales en `eventos` debe dejarlos por fuera (`perfil_id is not null`).
- `decisiones_confianza` en las 3 rondas (`base`, `semana4` y `semana8`) de los 4 juegos, con
  `sintetico = true`, y sus `resultados_confianza` (emparejados con personas de otra entidad, al día siguiente).
- `dominio` de hoy (= semana 8) en las 10 habilidades y `fotos_dominio` de las 3 rondas.

Efecto verdadero de una práctica completada (app/impacto/simulacion.py), lo que el 2SLS (LATE) debe recuperar:
- prosocialidad (y la generosidad, la equidad, la confiabilidad y la cooperación): +0,003 (10 prácticas: +3 puntos);
- confianza neta: +0,0035 (10 prácticas: +3,5 puntos);
- dominio promedio P(L): +0,006 (10 prácticas: +6 puntos).
El efecto verdadero de la invitación (ITT) es ese efecto por la diferencia de práctica entre Z = 1 y Z = 0.
Además, quien está más motivado (u) practica más **y** mejora solo (+0,03 por desviación en la semana 8, la
mitad en la 4; +0,04 en el dominio): por eso el MCO simple sobreestima el efecto y el 2SLS no.
Es una simulación del diseño: muestra que el método recupera un efecto conocido. No es evidencia de impacto.
"""

import argparse
import sys
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np

API = Path(__file__).resolve().parents[1]
if str(API) not in sys.path:
    sys.path.insert(0, str(API))

from sqlalchemy import BigInteger, Engine, MetaData, create_engine, delete, event, insert, select  # noqa: E402
from sqlalchemy.dialects.postgresql import JSONB  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402
from sqlalchemy.ext.compiler import compiles  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.db import modelos as m  # noqa: E402
from app.impacto.datos import TIPOS_PRACTICA  # noqa: E402
from app.impacto.indices import (  # noqa: E402
    FICHAS,
    MONTOS_RECIBIDOS,
    MULTIPLICADOR_BIENES,
    MULTIPLICADOR_CONFIANZA,
    TAMANO_GRUPO_BIENES,
    UMBRAL_BIENES,
)
from app.impacto.simulacion import EFECTO_CONFIANZA_NETA, EFECTO_DOMINIO, EFECTO_PROSOCIALIDAD  # noqa: E402

N = 200
SEMILLA = 20261213
SEMANAS = 8
PROB_Z = 0.5
PRACTICA_SEMANAL = 3.0  # inicios por semana de una persona promedio sin invitación
EFECTO_INVITACION = 0.7  # log del multiplicador de la práctica para quien hace caso a la invitación
CUMPLIMIENTO = 0.75  # fracción de los invitados que hace caso
CASI_NO_PRACTICA = 0.06
MAXIMO_SEMANAL = 6.0  # la sesión es diaria: nadie promedia más de 6 inicios por semana
PESO_MOTIVACION = 0.35  # log del multiplicador de la práctica por desviación de motivación
PROB_POPUP = 0.6
TASA_COMPLETA = 0.75  # fracción promedio de los inicios que termina en una práctica completa
PESO_MOTIVACION_COMPLETA = 0.05  # quien es más motivado completa más
PROB_JUEGO = 0.45  # una sesión completa es un juego; si no, una ronda de 1 a 3 preguntas
MAXIMO_PREGUNTAS = 3
SESGO_MOTIVACION = 0.03  # mejora sola por desviación de motivación (sesga el MCO simple)
SESGO_MOTIVACION_DOMINIO = 0.04
PROB_CANAL = {"ventanilla": 0.5, "telefono": 0.25, "digital": 0.25}
ALIAS = "Jugador sintético"
VERSION_CONSENTIMIENTO = "sintetico-demo"
ESPACIO = uuid.UUID("5f1e7a2c-0b3d-4c8e-9a6f-2d4b8c0e1a3f")  # ids estables: uuid5(ESPACIO, "sintetico-001")
HOSTS_LOCALES = ("localhost", "127.0.0.1", "::1", "")

# Perfil de cada entidad (si la tabla trae otra, va sin ajustes): práctica (×), prosocialidad, confianza neta y
# dominio de partida por dimensión. Movilidad y Hacienda se parecen, Salud y Educación también, y la Secretaría
# General es distinta: así el gemelo por entidad tiene algo que mostrar.
PERFIL_ENTIDAD: dict[str, dict[str, Any]] = {
    "Secretaría General": {"practica": 1.25, "prosocial": 0.05, "neta": 0.03,
                           "dominio": {"tecnica": 0.06, "socioemocional": 0.02, "estrategica": 0.08}},
    "Secretaría de Movilidad": {"practica": 0.85, "prosocial": -0.04, "neta": -0.03,
                                "dominio": {"tecnica": 0.04, "socioemocional": -0.05, "estrategica": 0.0}},
    "Secretaría de Hacienda": {"practica": 0.9, "prosocial": -0.03, "neta": -0.02,
                               "dominio": {"tecnica": 0.05, "socioemocional": -0.04, "estrategica": -0.01}},
    "Secretaría de Salud": {"practica": 1.05, "prosocial": 0.04, "neta": 0.02,
                            "dominio": {"tecnica": -0.03, "socioemocional": 0.06, "estrategica": 0.01}},
    "Secretaría de Educación": {"practica": 1.1, "prosocial": 0.03, "neta": 0.03,
                                "dominio": {"tecnica": -0.02, "socioemocional": 0.05, "estrategica": 0.03}},
}
PERFIL_CANAL: dict[str, dict[str, Any]] = {
    "ventanilla": {"practica": 0.9, "neta": 0.0, "dominio": {"socioemocional": 0.02}},
    "telefono": {"practica": 1.0, "neta": -0.01, "dominio": {}},
    "digital": {"practica": 1.15, "neta": 0.01, "dominio": {"tecnica": 0.03}},
}
SIN_PERFIL: dict[str, Any] = {"practica": 1.0, "prosocial": 0.0, "neta": 0.0, "dominio": {}}

RONDAS = ("base", "semana4", "semana8")
PESO_RONDA = {"base": 0.0, "semana4": 0.5, "semana8": 1.0}
DIA_RONDA = {"base": 0, "semana4": 28, "semana8": 56}


# --- Base local de prueba (SQLite) ---------------------------------------------------------------------------

TABLAS_SQLITE = (
    m.Entidad, m.Servidor, m.Perfil, m.Habilidad, m.Dominio, m.ConsentimientoConfianza, m.DecisionConfianza,
    m.ResultadoConfianza, m.InicioPractica, m.FotoDominio, m.Evento,
)


@compiles(JSONB, "sqlite")
def _jsonb_en_sqlite(_tipo, _compilador, **_):
    return "JSON"


@compiles(BigInteger, "sqlite")
def _bigint_en_sqlite(_tipo, _compilador, **_):
    return "INTEGER"  # así `id ... primary key` es el rowid y se numera solo, como la identidad de Postgres


def _funciones_sqlite(conexion, _registro) -> None:
    import json

    def tipo_json(valor):
        dato = json.loads(valor)
        return "array" if isinstance(dato, list) else "object" if isinstance(dato, dict) else "otro"

    conexion.create_function("jsonb_typeof", 1, tipo_json)


def preparar_sqlite(motor: Engine) -> None:
    """Crea en SQLite las tablas que usan la siembra y el panel, con las 5 entidades y las 10 habilidades."""
    event.listen(motor, "connect", _funciones_sqlite)
    motor.dispose()  # las conexiones nuevas ya traen jsonb_typeof
    copia = MetaData()
    tablas = [modelo.__table__.to_metadata(copia) for modelo in TABLAS_SQLITE]
    for tabla in tablas:
        for columna in tabla.columns:  # '[]'::jsonb es de Postgres; el valor por defecto lo pone Python
            if columna.server_default is not None and "::" in str(getattr(columna.server_default, "arg", "")):
                columna.server_default = None
    copia.create_all(motor, tables=tablas)
    with Session(motor) as sesion:
        if not sesion.scalar(select(m.Entidad.id).limit(1)):
            sesion.add_all(m.Entidad(nombre=nombre) for nombre in PERFIL_ENTIDAD)
        existentes = set(sesion.scalars(select(m.Habilidad.id)))
        sesion.add_all(
            m.Habilidad(id=h, nombre=h.replace("_", " ").capitalize(), dimension=d, criterios=[])
            for h, d in m.DIMENSION_DE_HABILIDAD.items()
            if h not in existentes
        )
        sesion.commit()


# --- Generación ----------------------------------------------------------------------------------------------


def _fichas(x: float, maximo: int = FICHAS) -> int:
    return int(round(maximo * min(max(x, 0.0), 1.0)))


@dataclass
class Jugador:
    id: uuid.UUID
    alias: str
    entidad_id: uuid.UUID
    entidad: str
    canal: str
    z: bool
    motivacion: float
    inicios: list[tuple[datetime, str]]
    practicas: list[tuple[datetime, str]]  # prácticas completadas: (momento, juego_completado o respuesta_pregunta)
    practica: dict[str, int]  # D por ronda
    momentos: dict[str, datetime]
    decisiones: dict[str, dict[str, dict]]
    dominio: dict[str, dict[str, float]]  # ronda -> habilidad -> P(L)


def _perfil(nombre: str, tabla: dict[str, dict[str, Any]]) -> dict[str, Any]:
    return {**SIN_PERFIL, **tabla.get(nombre, {})}


def generar(
    entidades: list[tuple[uuid.UUID, str]],
    habilidades: list[str],
    inicio: datetime,
    n: int = N,
    semilla: int = SEMILLA,
) -> list[Jugador]:
    """Los jugadores con todas sus decisiones, prácticas y dominio. Misma semilla, mismos datos (salvo las fechas,
    que cuentan desde `inicio`, la ronda base)."""
    rng = np.random.default_rng(semilla)
    orden_entidades = [entidades[i % len(entidades)] for i in range(n)]
    rng.shuffle(orden_entidades)
    canales = list(PROB_CANAL)
    z = np.zeros(n, dtype=bool)
    z[rng.permutation(n)[: int(round(n * PROB_Z))]] = True

    jugadores = []
    for i in range(n):
        entidad_id, entidad = orden_entidades[i]
        canal = canales[int(rng.choice(len(canales), p=list(PROB_CANAL.values())))]
        pe, pc = _perfil(entidad, PERFIL_ENTIDAD), _perfil(canal, PERFIL_CANAL)
        u = float(rng.normal())
        cumple = bool(rng.random() < CUMPLIMIENTO)

        # Práctica: inicios por semana (Poisson) durante 8 semanas después de la base.
        lam = PRACTICA_SEMANAL * pe["practica"] * pc["practica"] * np.exp(PESO_MOTIVACION * u)
        if z[i] and cumple:
            lam *= np.exp(EFECTO_INVITACION)
        lam = min(lam, MAXIMO_SEMANAL)
        if rng.random() < CASI_NO_PRACTICA:
            lam = 0.15
        prob_popup = (PROB_POPUP if cumple else 0.08) if z[i] else 0.0
        inicios = []
        for semana in range(SEMANAS):
            for _ in range(int(rng.poisson(lam))):
                momento = inicio + timedelta(days=7 * semana, hours=6) + timedelta(seconds=float(rng.uniform(0, 6.5 * 86400)))
                inicios.append((momento, "popup_random" if rng.random() < prob_popup else "boton_normal"))
        inicios.sort()
        # Práctica completada (D): no todo inicio termina; una sesión completa es un juego o de 1 a 3 preguntas.
        completa = min(max(TASA_COMPLETA + PESO_MOTIVACION_COMPLETA * u + rng.normal(0, 0.08), 0.35), 0.98)
        practicas: list[tuple[datetime, str]] = []
        for momento, _ in inicios:
            if rng.random() >= completa:
                continue
            if rng.random() < PROB_JUEGO:
                practicas.append((momento + timedelta(minutes=float(rng.uniform(3, 8))), "juego_completado"))
            else:
                for k in range(int(rng.integers(1, MAXIMO_PREGUNTAS + 1))):
                    practicas.append((momento + timedelta(minutes=1 + k + float(rng.uniform(0, 0.9))), "respuesta_pregunta"))
        momentos = {r: inicio + timedelta(days=DIA_RONDA[r], minutes=float(rng.uniform(30, 300))) for r in RONDAS}
        practica = {r: sum(1 for t, _ in practicas if momentos["base"] < t <= momentos[r]) for r in RONDAS}

        # Conducta: una prosocialidad y una confianza neta latentes que la práctica sube.
        p0 = 0.40 + pe["prosocial"] + 0.05 * u + rng.normal(0, 0.07)
        n0 = 0.05 + pe["neta"] + pc["neta"] + rng.normal(0, 0.09)
        decisiones: dict[str, dict[str, dict]] = {}
        for r in RONDAS:
            d, w = practica[r], PESO_RONDA[r]
            p = p0 + EFECTO_PROSOCIALIDAD * d + SESGO_MOTIVACION * u * w + rng.normal(0, 0.03)
            neta = n0 + EFECTO_CONFIANZA_NETA * d + SESGO_MOTIVACION * u * w + rng.normal(0, 0.03)
            da = _fichas(p - 0.15 + rng.normal(0, 0.06))
            devuelve_fraccion = min(max(p - 0.07 + rng.normal(0, 0.05), 0.0), 1.0)
            decisiones[r] = {
                "dictador": {"da": da},
                "ultimatum": {
                    "oferta": _fichas(p + 0.03 + rng.normal(0, 0.05)),
                    "minimo_aceptable": _fichas(0.25 + 0.4 * (p - 0.40) + rng.normal(0, 0.07)),
                },
                "confianza": {
                    "envia": _fichas(da / FICHAS + neta + rng.normal(0, 0.03)),
                    "devuelve": {
                        str(k): int(min(max(round(devuelve_fraccion * k + rng.normal(0, 0.35)), 0), k))
                        for k in MONTOS_RECIBIDOS
                    },
                },
                "bienes_publicos": {"aporta": _fichas(p + 0.10 + rng.normal(0, 0.08))},
            }

        # Dominio: de partida según entidad y canal; la práctica lo sube.
        partida = {}
        for h in habilidades:
            dim = m.DIMENSION_DE_HABILIDAD.get(h, "tecnica")
            ajuste = pe["dominio"].get(dim, 0.0) + pc["dominio"].get(dim, 0.0)
            partida[h] = min(max(0.30 + ajuste + 0.02 * u + rng.normal(0, 0.06), 0.05), 0.85)
        dominio = {}
        for r in RONDAS:
            d, w = practica[r], PESO_RONDA[r]
            dominio[r] = {
                h: round(min(max(
                    partida[h] + (EFECTO_DOMINIO * d + SESGO_MOTIVACION_DOMINIO * u * w + rng.normal(0, 0.03)) * (w > 0),
                    0.01), 0.9999), 4)
                for h in habilidades
            }

        jugadores.append(Jugador(
            id=uuid.uuid5(ESPACIO, f"sintetico-{i + 1:03d}"),
            alias=f"{ALIAS} {i + 1:03d}",
            entidad_id=entidad_id,
            entidad=entidad,
            canal=canal,
            z=bool(z[i]),
            motivacion=u,
            inicios=inicios,
            practicas=practicas,
            practica=practica,
            momentos=momentos,
            decisiones=decisiones,
            dominio=dominio,
        ))
    return jugadores


# --- Emparejamiento y pagos (resultados_confianza) -----------------------------------------------------------


def grupos_de(personas: list[tuple[int, str]], tamano: int, rng: np.random.Generator) -> list[list[int]]:
    """Grupos de `tamano` (2 o 4) con personas de entidades distintas cuando se puede. Si sobran, el último
    grupo se completa con personas ya emparejadas (solo cuenta el pago de quien sobró)."""
    pendientes = [personas[i] for i in rng.permutation(len(personas))]
    grupos: list[list[int]] = []
    while pendientes:
        grupo = [pendientes.pop(0)]
        while len(grupo) < tamano and pendientes:
            usadas = {e for _, e in grupo}
            j = next((k for k, (_, e) in enumerate(pendientes) if e not in usadas), 0)
            grupo.append(pendientes.pop(j))
        grupos.append([i for i, _ in grupo])
    if len(grupos) > 1 and len(grupos[-1]) < tamano:
        otros = [i for g in grupos[:-1] for i in g]
        relleno = rng.choice(otros, size=tamano - len(grupos[-1]), replace=False)
        grupos[-1] = grupos[-1] + [int(i) for i in relleno]
    return grupos


def pagos(juego: str, grupo: list[dict], rng: np.random.Generator) -> list[tuple[int, dict]]:
    """Fichas y detalle de cada decisión del grupo (método de estrategia; en parejas, una moneda decide quién
    juega el primer rol)."""
    if juego == "bienes_publicos":
        aportes = [g["aporta"] for g in grupo]
        total = sum(aportes)
        logrado = total >= UMBRAL_BIENES
        reparto = total * MULTIPLICADOR_BIENES // len(grupo) if logrado else 0
        detalle = {"total": total, "umbral": UMBRAL_BIENES, "logrado": logrado}
        return [(FICHAS - a + reparto, {**detalle, "aporte": a}) for a in aportes]
    primero, segundo = (0, 1) if rng.random() < 0.5 else (1, 0)
    a, b = grupo[primero], grupo[segundo]
    salida: list[tuple[int, dict]] = [(0, {}), (0, {})]
    if juego == "dictador":
        salida[primero] = (FICHAS - a["da"], {"rol": "reparte", "dado": a["da"]})
        salida[segundo] = (a["da"], {"rol": "recibe", "dado": a["da"]})
    elif juego == "ultimatum":
        acepta = a["oferta"] >= b["minimo_aceptable"]
        salida[primero] = (FICHAS - a["oferta"] if acepta else 0, {"rol": "propone", "oferta": a["oferta"], "aceptada": acepta})
        salida[segundo] = (a["oferta"] if acepta else 0, {"rol": "responde", "oferta": a["oferta"], "aceptada": acepta})
    else:  # confianza
        enviado = a["envia"]
        recibido = MULTIPLICADOR_CONFIANZA * enviado
        devuelto = int(b["devuelve"].get(str(recibido), 0)) if enviado else 0
        detalle = {"enviado": enviado, "recibido": recibido, "devuelto": devuelto}
        salida[primero] = (FICHAS - enviado + devuelto, {"rol": "envia", **detalle})
        salida[segundo] = (FICHAS + recibido - devuelto, {"rol": "devuelve", **detalle})
    return salida


# --- Escritura -----------------------------------------------------------------------------------------------


def _borrar_eventos(sesion: Session) -> None:
    """Los eventos de práctica de los sintéticos: sin perfil y con `datos.sintetico = true`."""
    filas = sesion.execute(
        select(m.Evento.id, m.Evento.datos).where(m.Evento.perfil_id.is_(None), m.Evento.tipo.in_(TIPOS_PRACTICA))
    ).all()
    ids = [i for i, datos in filas if isinstance(datos, dict) and datos.get("sintetico") is True]
    for k in range(0, len(ids), 1000):
        sesion.execute(delete(m.Evento).where(m.Evento.id.in_(ids[k:k + 1000])))


def borrar(sesion: Session) -> int:
    """Quita los sintéticos y todo lo suyo. Devuelve cuántos servidores borró."""
    _borrar_eventos(sesion)
    ids = select(m.Servidor.id).where(m.Servidor.sintetico.is_(True))
    decisiones = select(m.DecisionConfianza.id).where(m.DecisionConfianza.servidor_id.in_(ids))
    sesion.execute(delete(m.ResultadoConfianza).where(m.ResultadoConfianza.decision_id.in_(decisiones)))
    for modelo in (m.DecisionConfianza, m.InicioPractica, m.FotoDominio, m.Dominio, m.ConsentimientoConfianza):
        sesion.execute(delete(modelo).where(modelo.servidor_id.in_(ids)))
    return sesion.execute(delete(m.Servidor).where(m.Servidor.sintetico.is_(True))).rowcount or 0


def sembrar(sesion: Session, ahora: datetime, n: int = N, semilla: int = SEMILLA) -> list[Jugador]:
    """Borra los sintéticos que haya y crea `n` nuevos. La semana 8 queda ayer. No hace commit."""
    borrar(sesion)
    entidades = [(fila.id, fila.nombre) for fila in sesion.execute(select(m.Entidad.id, m.Entidad.nombre).order_by(m.Entidad.nombre))]
    if not entidades:
        raise SystemExit("No hay entidades en la base: corre las migraciones (la 0002 crea las 5 entidades).")
    habilidades = [h for h in m.DIMENSION_DE_HABILIDAD if h in set(sesion.scalars(select(m.Habilidad.id)))]
    if not habilidades:
        raise SystemExit("No hay habilidades en la base: corre las migraciones (la 0007 crea las 10).")
    inicio = (ahora - timedelta(days=DIA_RONDA["semana8"] + 1)).replace(microsecond=0)
    jugadores = generar(entidades, habilidades, inicio, n, semilla)
    rng = np.random.default_rng(semilla + 1)

    sesion.execute(insert(m.Servidor), [
        {"id": j.id, "entidad_id": j.entidad_id, "alias": j.alias, "canal": j.canal, "sintetico": True,
         "pop_up_asignado": j.z, "pop_up_sorteado": inicio - timedelta(hours=1), "autorizacion_fecha": None}
        for j in jugadores
    ])
    sesion.execute(insert(m.ConsentimientoConfianza), [
        {"servidor_id": j.id, "version": VERSION_CONSENTIMIENTO, "aceptado": inicio - timedelta(minutes=30)}
        for j in jugadores
    ])
    sesion.execute(insert(m.InicioPractica), [
        {"servidor_id": j.id, "origen": origen, "creado": momento} for j in jugadores for momento, origen in j.inicios
    ])
    eventos = [
        {"perfil_id": None, "tipo": tipo, "datos": {"servidor_id": str(j.id), "sintetico": True}, "creado": momento}
        for j in jugadores for momento, tipo in j.practicas
    ]
    if eventos:
        sesion.execute(insert(m.Evento), eventos)
    sesion.execute(insert(m.DecisionConfianza), [
        {"servidor_id": j.id, "ronda": r, "juego": juego, "decision": decision, "sintetico": True,
         "creado": j.momentos[r] + timedelta(minutes=k)}
        for j in jugadores for r in RONDAS for k, (juego, decision) in enumerate(j.decisiones[r].items())
    ])
    sesion.execute(insert(m.FotoDominio), [
        {"servidor_id": j.id, "ronda": r, "habilidad_id": h, "p_dominio": p, "creado": j.momentos[r]}
        for j in jugadores for r in RONDAS for h, p in j.dominio[r].items()
    ])
    final = inicio + timedelta(days=DIA_RONDA["semana8"])
    preguntas = {j.id: sum(1 for t, tipo in j.practicas if tipo == "respuesta_pregunta" and t <= j.momentos["semana8"]) for j in jugadores}
    sesion.execute(insert(m.Dominio), [
        {"servidor_id": j.id, "habilidad_id": h, "p_dominio": p, "theta": round(float(rng.normal(0.01 * j.practica["semana8"], 0.4)), 3),
         "intentos": int(rng.binomial(preguntas[j.id], 1 / len(habilidades))) if preguntas[j.id] else 0,
         "dominada_en": final - timedelta(days=6) if p >= 0.95 else None, "actualizado": final}
        for j in jugadores for h, p in j.dominio["semana8"].items()
    ])

    # Resultados: se emparejan al día siguiente de cada ronda, con personas de otra entidad.
    por_jugador = {j.id: j for j in jugadores}
    filas = sesion.execute(
        select(m.DecisionConfianza.id, m.DecisionConfianza.servidor_id, m.DecisionConfianza.ronda, m.DecisionConfianza.juego)
        .where(m.DecisionConfianza.sintetico.is_(True))
        .order_by(m.DecisionConfianza.servidor_id, m.DecisionConfianza.ronda, m.DecisionConfianza.juego)
    ).all()
    resultados = []
    for r in RONDAS:
        for juego in ("dictador", "ultimatum", "confianza", "bienes_publicos"):
            de_ronda = [f for f in filas if f.ronda == r and f.juego == juego and f.servidor_id in por_jugador]
            tamano = TAMANO_GRUPO_BIENES if juego == "bienes_publicos" else 2
            indices = grupos_de([(k, por_jugador[f.servidor_id].entidad) for k, f in enumerate(de_ronda)], tamano, rng)
            ya = set()
            for grupo in indices:
                if len(grupo) < 2:
                    continue
                decisiones = [por_jugador[de_ronda[k].servidor_id].decisiones[r][juego] for k in grupo]
                for posicion, (fichas, detalle) in enumerate(pagos(juego, decisiones, rng)):
                    k = grupo[posicion]
                    if k in ya:
                        continue  # relleno: ya tiene su resultado
                    ya.add(k)
                    jugador = por_jugador[de_ronda[k].servidor_id]
                    resultados.append({
                        "decision_id": de_ronda[k].id,
                        "contrapartes": [de_ronda[o].id for o in grupo if o != k],
                        "fichas": int(fichas),
                        "detalle": {**detalle, "sintetico": True},
                        "creado": jugador.momentos[r] + timedelta(days=1),
                    })
    sesion.execute(insert(m.ResultadoConfianza), resultados)
    return jugadores


def _es_local(url: str) -> bool:
    datos = make_url(url)
    return datos.get_backend_name() == "sqlite" or (datos.host or "") in HOSTS_LOCALES


def resumen(sesion: Session) -> list[str]:
    """Lo que estima el panel frente al efecto verdadero (semana 8, por cada práctica)."""
    from app.impacto import datos
    from app.impacto.panel import construir_panel

    panel = construir_panel(datos.cargar(sesion, "sinteticos"), "sinteticos", datetime.now(UTC))
    lineas = []
    for e in panel["estimaciones"]:
        if e["ronda"] != "semana8" or e["estado"] != "listo":
            continue
        itt, ef, mco, real = e["itt"], e["efecto"], e["mco"], e["verdadero"] or {}
        lineas.append(
            f"· {e['resultado']}: ITT {itt['valor']:+.4f} (IC {itt['ic_bajo']:+.4f} a {itt['ic_alto']:+.4f}; "
            f"verdadero {real.get('itt', float('nan')):+.4f}) · 2SLS {ef['valor']:+.4f} "
            f"(IC {ef['ic_bajo']:+.4f} a {ef['ic_alto']:+.4f}; verdadero {real.get('efecto', float('nan')):+.4f}) · "
            f"MCO {mco['valor']:+.4f} · F = {e['f_primera_etapa']:.1f} · N = {e['n']}"
        )
    return lineas


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Siembra (o borra) los 200 jugadores sintéticos de la demo.")
    parser.add_argument("--url", help="base de datos; por defecto DATABASE_URL")
    parser.add_argument("--borrar", action="store_true", help="solo quita los sintéticos")
    parser.add_argument("--produccion", action="store_true", help="obligatorio si la base no es local")
    parser.add_argument("--crear-tablas", action="store_true", help="solo SQLite: crea las tablas, entidades y habilidades")
    parser.add_argument("--n", type=int, default=N, help=f"cuántos jugadores (por defecto {N})")
    parser.add_argument("--semilla", type=int, default=SEMILLA, help=f"semilla (por defecto {SEMILLA})")
    args = parser.parse_args(argv)

    from app.config import Config

    url = Config(database_url=args.url).url_base if args.url else Config().url_base
    if not url:
        print("✗ Falta la base: pasa --url o define DATABASE_URL.")
        return 1
    if not _es_local(url) and not args.produccion:
        print("✗ La base no es local. Si de verdad quieres sembrar ahí, agrega --produccion.")
        return 1
    motor = create_engine(url, connect_args={"prepare_threshold": None} if url.startswith("postgresql+psycopg") else {})
    if args.crear_tablas:
        if make_url(url).get_backend_name() != "sqlite":
            print("✗ --crear-tablas es solo para SQLite; en Postgres las tablas las crean las migraciones.")
            return 1
        preparar_sqlite(motor)
    elif make_url(url).get_backend_name() == "sqlite":
        event.listen(motor, "connect", _funciones_sqlite)

    from sqlalchemy.exc import IntegrityError, ProgrammingError

    try:
        with Session(motor) as sesion:
            if args.borrar:
                borrados = borrar(sesion)
                sesion.commit()
                print(f"✓ Sintéticos borrados: {borrados}.")
                return 0
            jugadores = sembrar(sesion, datetime.now(UTC), args.n, args.semilla)
            sesion.commit()
            print(f"✓ {len(jugadores)} jugadores sintéticos: {sum(j.z for j in jugadores)} con invitación (Z=1).")
            print(f"✓ Inicios de práctica: {sum(len(j.inicios) for j in jugadores)}; "
                  f"prácticas completadas (eventos): {sum(len(j.practicas) for j in jugadores)}; "
                  f"decisiones: {len(jugadores) * 12}.")
            for linea in resumen(sesion):
                print(linea)
    except (IntegrityError, ProgrammingError) as error:
        print(f"✗ La base rechazó la siembra: {error.orig}")
        print("¿Falta aplicar la migración 0014 (fotos_dominio) o hay otra tabla que apunta a los sintéticos?")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Panel de confianza e impacto para el admin (HAC-33 a HAC-36, formato `impacto_panel`, SPEC §8.5).

Todo sale agregado: cada promedio, conteo o estimación es de un grupo de 10 personas o más. Un grupo con menos
sale con `pequeno: true` y sin números (ni siquiera su tamaño). Ningún dato es de una persona.

El resultado principal es el ITT (efecto de recibir la invitación, la forma reducida); el 2SLS es secundario: el
efecto en quienes practican más por la invitación (LATE). D es la práctica completada (ver `datos.py`). Si todos
los datos son sintéticos, cada estimación trae el efecto verdadero del proceso generador (`simulacion.py`).
"""

import csv
import io
import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime

from app.db.modelos import CANALES, DIMENSION_DE_HABILIDAD, DIMENSIONES, P_L0
from app.impacto.datos import Fuente, Persona
from app.impacto.estimacion import SinDatosSuficientes, estimar
from app.impacto.gemelos import Grupo, gemelos
from app.impacto.indices import MEDIDAS, RONDAS, Indices, indices_de
from app.impacto.simulacion import VERDADERO

MINIMO_GRUPO = 10
RONDAS_SEGUIMIENTO = ("semana4", "semana8")
RESULTADOS = ("prosocialidad", "confianza_neta", "confiabilidad", "generosidad", "dominio")
# Lo que se cuenta en la distribución: (juego, campo de la decisión).
CAMPOS_DISTRIBUCION = (
    ("dictador", "da"),
    ("ultimatum", "oferta"),
    ("ultimatum", "minimo_aceptable"),
    ("confianza", "envia"),
    ("bienes_publicos", "aporta"),
)
VALORES = (*MEDIDAS, "dominio", "practica")  # lo que trae cada bloque de valores
SIN_ENTIDAD = "Sin entidad"
NOMBRE_CANAL = {"ventanilla": "Ventanilla", "telefono": "Teléfono", "digital": "Digital"}
AVISO_SINTETICOS = "Datos sintéticos de demostración"
SEGUNDOS_SEMANA = 7 * 24 * 3600
# Poder estadístico: efecto mínimo detectable con 80 % de poder y α = 0,05 (dos colas).
Z_975 = 1.959964
Z_80 = 0.841621
N_PODER = (200, 500, 1000)


def _redondo(valor: float | None, decimales: int = 4) -> float | None:
    if valor is None or not math.isfinite(valor):
        return None
    return round(float(valor), decimales)


def _promedio(valores: Iterable[float | None]) -> float | None:
    lista = [v for v in valores if v is not None]
    return sum(lista) / len(lista) if lista else None


@dataclass
class Medicion:
    """Lo de una persona en una ronda: sus índices, su dominio promedio y su práctica desde la base."""

    indices: Indices
    dominio: float | None
    practica: int | None  # D: prácticas completadas entre la base y esta ronda; None sin base

    def valor(self, medida: str) -> float | None:
        if medida == "dominio":
            return self.dominio
        if medida == "practica":
            return None if self.practica is None else float(self.practica)
        return getattr(self.indices, medida)


def _dominio_promedio(por_habilidad: dict[str, float]) -> float:
    return sum(por_habilidad.get(h, P_L0) for h in DIMENSION_DE_HABILIDAD) / len(DIMENSION_DE_HABILIDAD)


def dominio_en(persona: Persona, ronda: str) -> float | None:
    """P(L) promedio de las diez habilidades en esa ronda: la foto (`fotos_dominio`) si existe.

    Sin foto: en la base, P(L0) = 0,30 (la base se juega al entrar, antes de practicar); en la última ronda que
    jugó la persona, su dominio de hoy; en otra ronda, no se sabe (None)."""
    if ronda in persona.fotos:
        return _dominio_promedio(persona.fotos[ronda])
    if ronda == "base":
        return P_L0
    jugadas = [r for r in RONDAS if r in persona.decisiones]
    if jugadas and jugadas[-1] == ronda:
        return _dominio_promedio(persona.dominio)
    return None


def practica_hasta(persona: Persona, ronda: str) -> int | None:
    """D: prácticas completadas después de la primera decisión de la base y hasta la primera de `ronda`."""
    inicio = persona.momentos.get("base")
    fin = persona.momentos.get(ronda)
    if inicio is None or fin is None:
        return None
    return sum(1 for t in persona.practicas if inicio < t <= fin)


def mediciones(persona: Persona) -> dict[str, Medicion]:
    return {
        ronda: Medicion(indices_de(persona.decisiones[ronda]), dominio_en(persona, ronda), practica_hasta(persona, ronda))
        for ronda in RONDAS
        if ronda in persona.decisiones
    }


def _bloque(medidas: Sequence[Medicion]) -> dict:
    """Promedios de un grupo en una ronda; con menos de 10 personas, «grupo pequeño» sin números."""
    if len(medidas) < MINIMO_GRUPO:
        return {"n": None, "pequeno": True, "valores": None}
    valores = {v: _redondo(_promedio(m.valor(v) for m in medidas)) for v in VALORES}
    return {"n": len(medidas), "pequeno": False, "valores": valores}


def _por_ronda(personas: Sequence[Persona], medidas: dict, ronda: str) -> list[Medicion]:
    return [medidas[p.id][ronda] for p in personas if ronda in medidas[p.id]]


def seccion_indices(personas: Sequence[Persona], medidas: dict) -> list[dict]:
    grupos: list[tuple[str, str, list[Persona]]] = [("todas", "Todas las entidades", list(personas))]
    por_entidad: dict[str, list[Persona]] = {}
    for p in personas:
        por_entidad.setdefault(p.entidad or SIN_ENTIDAD, []).append(p)
    for i, nombre in enumerate(sorted(por_entidad, key=lambda e: (e == SIN_ENTIDAD, e))):
        grupos.append((f"entidad-{i + 1}", nombre, por_entidad[nombre]))
    return [
        {
            "id": id_,
            "nombre": nombre,
            "rondas": [{"ronda": r, **_bloque(_por_ronda(gente, medidas, r))} for r in RONDAS],
        }
        for id_, nombre, gente in grupos
    ]


def seccion_comparacion(personas: Sequence[Persona], medidas: dict) -> list[dict]:
    con = [p for p in personas if p.z is True]
    sin = [p for p in personas if p.z is False]
    return [
        {"ronda": r, "z1": _bloque(_por_ronda(con, medidas, r)), "z0": _bloque(_por_ronda(sin, medidas, r))}
        for r in RONDAS
    ]


def seccion_distribucion(personas: Sequence[Persona]) -> list[dict]:
    salida = []
    for juego, campo in CAMPOS_DISTRIBUCION:
        for ronda in RONDAS:
            valores = []
            for p in personas:
                decision = p.decisiones.get(ronda, {}).get(juego)
                fichas = decision.get(campo) if isinstance(decision, dict) else None
                if isinstance(fichas, int) and not isinstance(fichas, bool) and 0 <= fichas <= 10:
                    valores.append(fichas)
            pequeno = len(valores) < MINIMO_GRUPO
            conteos = None if pequeno else [valores.count(f) for f in range(11)]
            salida.append({
                "juego": juego,
                "campo": campo,
                "ronda": ronda,
                "n": None if pequeno else len(valores),
                "pequeno": pequeno,
                "conteos": conteos,
            })
    return salida


def _muestra(personas: Sequence[Persona], medidas: dict, resultado: str, ronda: str):
    """(y, d, z, y0, entidades) de quienes tienen sorteo, base y ronda."""
    y, d, z, y0, grupos = [], [], [], [], []
    for p in personas:
        propias = medidas[p.id]
        if p.z is None or "base" not in propias or ronda not in propias:
            continue
        antes, despues = propias["base"].valor(resultado), propias[ronda].valor(resultado)
        practica = propias[ronda].practica
        if antes is None or despues is None or practica is None:
            continue
        y.append(despues)
        d.append(practica)
        z.append(p.z)
        y0.append(antes)
        grupos.append(p.entidad)
    return y, d, z, y0, grupos


def _diferencia_practica(d: Sequence[int], z: Sequence[bool]) -> float:
    con = [x for x, zi in zip(d, z, strict=True) if zi]
    sin = [x for x, zi in zip(d, z, strict=True) if not zi]
    return sum(con) / len(con) - sum(sin) / len(sin)


def _desviacion(y: Sequence[float]) -> float:
    media = sum(y) / len(y)
    return math.sqrt(sum((v - media) ** 2 for v in y) / (len(y) - 1))


def _coef(c, decimales: int = 6) -> dict:
    return {k: _redondo(v, decimales) for k, v in c.como_dict().items()}


def seccion_estimaciones(personas: Sequence[Persona], medidas: dict, simulacion: bool) -> list[dict]:
    """ITT (principal), 2SLS/LATE (secundario), primera etapa y MCO de cada resultado en cada ronda de seguimiento.
    En una simulación, `verdadero` trae el efecto del proceso generador: el LATE por práctica y el ITT de esta
    muestra (efecto por práctica × diferencia de práctica entre Z = 1 y Z = 0)."""
    salida = []
    for resultado in RESULTADOS:
        for ronda in RONDAS_SEGUIMIENTO:
            y, d, z, y0, grupos = _muestra(personas, medidas, resultado, ronda)
            item: dict = {"resultado": resultado, "ronda": ronda}
            try:
                e = estimar(y, d, z, y0, grupos)
            except SinDatosSuficientes as error:
                n = len(y)
                salida.append({
                    **item,
                    "estado": "insuficiente",
                    "motivo": str(error),
                    "n": n if n >= MINIMO_GRUPO else None,
                })
                continue
            diferencia = _diferencia_practica(d, z)
            beta = VERDADERO.get(resultado) if simulacion else None
            salida.append({
                **item,
                "estado": "listo",
                "n": e.n,
                "n_z1": e.n_z1,
                "n_z0": e.n_z0,
                "promedio_base": _redondo(sum(y0) / len(y0)),
                "promedio_ronda": _redondo(sum(y) / len(y)),
                "desviacion": _redondo(_desviacion(y)),
                "diferencia_practica": _redondo(diferencia, 2),
                "itt": _coef(e.itt),
                "efecto": _coef(e.efecto),
                "primera_etapa": _coef(e.primera_etapa, 4),
                "f_primera_etapa": _redondo(e.f_primera_etapa, 2),
                "f_robusta": _redondo(e.f_robusta, 2),
                "mco": _coef(e.mco),
                "verdadero": None if beta is None else {"efecto": beta, "itt": _redondo(beta * diferencia, 6)},
            })
    return salida


def _r2_base(y: Sequence[float], y0: Sequence[float]) -> float | None:
    """R² de Y en la ronda sobre Y en la base (con constante)."""
    n = len(y)
    my, m0 = sum(y) / n, sum(y0) / n
    sxx = sum((a - m0) ** 2 for a in y0)
    syy = sum((b - my) ** 2 for b in y)
    if sxx == 0 or syy == 0:
        return None
    sxy = sum((a - m0) * (b - my) for a, b in zip(y0, y, strict=True))
    return min(max(sxy * sxy / (sxx * syy), 0.0), 1.0)


def seccion_poder(personas: Sequence[Persona], medidas: dict) -> dict:
    """Efecto mínimo detectable del ITT, en desviaciones estándar de Y, con 80 % de poder y α = 0,05, para N
    personas: (z₀,₉₇₅ + z₀,₈) · √(1 / (p(1−p)N)) · √(1 − R²), con p la fracción invitada y R² el de Y en la semana 8
    sobre su base (de estos datos: la simulación, si son sintéticos). El del 2SLS (por práctica) es el del ITT
    dividido entre la diferencia de práctica entre Z = 1 y Z = 0 (la primera etapa)."""
    resultados = []
    for resultado in RESULTADOS:
        y, d, z, y0, _ = _muestra(personas, medidas, resultado, "semana8")
        n_z1 = sum(1 for v in z if v)
        if len(y) < 20 or n_z1 < 10 or len(y) - n_z1 < 10:
            continue
        r2 = _r2_base(y, y0)
        if r2 is None:
            continue
        p = n_z1 / len(y)
        diferencia = _diferencia_practica(d, z)
        filas = []
        for n in N_PODER:
            mde = (Z_975 + Z_80) * math.sqrt(1 / (p * (1 - p) * n)) * math.sqrt(1 - r2)
            filas.append({
                "n": n,
                "mde_itt": _redondo(mde, 3),
                "mde_late": _redondo(mde / diferencia, 4) if diferencia > 0 else None,
            })
        resultados.append({
            "resultado": resultado,
            "r2_base": _redondo(r2, 3),
            "proporcion_invitados": _redondo(p, 3),
            "diferencia_practica": _redondo(diferencia, 2),
            "desviacion": _redondo(_desviacion(y)),
            "filas": filas,
        })
    if not resultados:
        return {"estado": "insuficiente", "motivo": "Hacen falta 20 personas o más con base, semana 8 y sorteo (10 por lado)."}
    return {"estado": "listo", "ronda": "semana8", "alfa": 0.05, "potencia": 0.8, "resultados": resultados}


def seccion_atricion(personas: Sequence[Persona]) -> list[dict]:
    """Por brazo del sorteo: de quienes jugaron la base, cuántos jugaron cada ronda de seguimiento."""
    salida = []
    for ronda in RONDAS_SEGUIMIENTO:
        item: dict = {"ronda": ronda}
        for clave, valor in (("z1", True), ("z0", False)):
            base = [p for p in personas if p.z is valor and "base" in p.decisiones]
            if len(base) < MINIMO_GRUPO:
                item[clave] = {"base": None, "con_ronda": None, "atricion": None, "pequeno": True}
                continue
            siguen = sum(1 for p in base if ronda in p.decisiones)
            item[clave] = {
                "base": len(base),
                "con_ronda": siguen,
                "atricion": _redondo(1 - siguen / len(base)),
                "pequeno": False,
            }
        salida.append(item)
    return salida


def _vector_gemelo(gente: Sequence[Persona], medidas: dict) -> dict[str, float | None]:
    """Promedios del grupo para el gemelo: dominio de hoy por dimensión, índices de la última ronda y práctica."""
    valores: dict[str, float | None] = {}
    for dimension in DIMENSIONES:
        habilidades = [h for h, d in DIMENSION_DE_HABILIDAD.items() if d == dimension]
        valores[f"dominio_{dimension}"] = _promedio(
            sum(p.dominio.get(h, P_L0) for h in habilidades) / len(habilidades) for p in gente
        )
    ultimas = [medidas[p.id][[r for r in RONDAS if r in medidas[p.id]][-1]] for p in gente if medidas[p.id]]
    for medida in ("confianza", "confiabilidad", "generosidad", "equidad", "cooperacion"):
        valores[medida] = _promedio(getattr(m.indices, medida) for m in ultimas)
    semanales = []
    for p in gente:
        inicio = p.momentos.get("base")
        fin = max(p.momentos.values()) if p.momentos else None
        if inicio is None or fin is None:
            continue
        semanas = max((fin - inicio).total_seconds() / SEGUNDOS_SEMANA, 1.0)
        semanales.append(sum(1 for t in p.practicas if inicio < t <= fin) / semanas)
    valores["practica_semanal"] = _promedio(semanales)
    return valores


def seccion_gemelos(personas: Sequence[Persona], medidas: dict) -> dict:
    def grupos_por(clave: Callable[[Persona], str | None], orden: Sequence[str] | None = None) -> list[Grupo]:
        por_grupo: dict[str, list[Persona]] = {}
        for p in personas:
            nombre = clave(p)
            if nombre:
                por_grupo.setdefault(nombre, []).append(p)
        nombres = [n for n in orden if n in por_grupo] if orden else sorted(por_grupo)
        return [Grupo(n, len(por_grupo[n]), _vector_gemelo(por_grupo[n], medidas)) for n in nombres]

    return {
        "por_entidad": gemelos(grupos_por(lambda p: p.entidad or SIN_ENTIDAD), MINIMO_GRUPO),
        "por_canal": gemelos(
            grupos_por(lambda p: NOMBRE_CANAL.get(p.canal or ""), [NOMBRE_CANAL[c] for c in CANALES]), MINIMO_GRUPO
        ),
    }


def construir_panel(personas: Sequence[Persona], fuente: Fuente, ahora: datetime) -> dict:
    """Todo el panel (formato `impacto_panel`)."""
    medidas = {p.id: mediciones(p) for p in personas}
    sinteticas = sum(1 for p in personas if p.sintetico)
    simulacion = 0 < sinteticas == len(personas)
    return {
        "generado": ahora.isoformat(),
        "fuente": fuente,
        "datos_sinteticos": sinteticas > 0,
        "simulacion": simulacion,
        "aviso": AVISO_SINTETICOS if sinteticas > 0 else None,
        "minimo_grupo": MINIMO_GRUPO,
        "personas": {"total": len(personas), "sinteticas": sinteticas, "reales": len(personas) - sinteticas},
        "indices": seccion_indices(personas, medidas),
        "comparacion": seccion_comparacion(personas, medidas),
        "distribucion": seccion_distribucion(personas),
        "estimaciones": seccion_estimaciones(personas, medidas, simulacion),
        "poder": seccion_poder(personas, medidas),
        "atricion": seccion_atricion(personas),
        "gemelos": seccion_gemelos(personas, medidas),
    }


COLUMNAS_CSV = ("seccion", "grupo", "ronda", "medida", "valor", "n", "detalle", "datos")


def panel_csv(panel: dict) -> str:
    """Los agregados del panel en formato largo (una fila por número), listo para Excel o Power BI."""
    datos = AVISO_SINTETICOS if panel["datos_sinteticos"] else "Datos reales"
    salida = io.StringIO()
    escritor = csv.writer(salida, lineterminator="\n")
    escritor.writerow(COLUMNAS_CSV)

    def fila(seccion: str, grupo: str, ronda: str, medida: str, valor, n, detalle: str = "") -> None:
        escritor.writerow((seccion, grupo, ronda, medida, "" if valor is None else valor, "" if n is None else n,
                           detalle, datos))

    def bloque(seccion: str, grupo: str, ronda: str, b: dict) -> None:
        if b["pequeno"]:
            fila(seccion, grupo, ronda, "", None, None, "grupo pequeño (menos de 10 personas)")
            return
        for medida, valor in b["valores"].items():
            fila(seccion, grupo, ronda, medida, valor, b["n"])

    for grupo in panel["indices"]:
        for r in grupo["rondas"]:
            bloque("indices", grupo["nombre"], r["ronda"], r)
    for r in panel["comparacion"]:
        bloque("comparacion", "Con invitación (Z=1)", r["ronda"], r["z1"])
        bloque("comparacion", "Sin invitación (Z=0)", r["ronda"], r["z0"])
    for d in panel["distribucion"]:
        nombre = f"{d['juego']}.{d['campo']}"
        if d["pequeno"]:
            fila("distribucion", nombre, d["ronda"], "", None, None, "grupo pequeño (menos de 10 personas)")
            continue
        for fichas, cuantas in enumerate(d["conteos"]):
            fila("distribucion", nombre, d["ronda"], f"fichas_{fichas}", cuantas, d["n"])
    for e in panel["estimaciones"]:
        if e["estado"] != "listo":
            fila("estimacion", e["resultado"], e["ronda"], "", None, e["n"], e.get("motivo", ""))
            continue
        for parte in ("itt", "efecto", "primera_etapa", "mco"):
            for clave, valor in e[parte].items():
                fila("estimacion", e["resultado"], e["ronda"], f"{parte}.{clave}", valor, e["n"])
        fila("estimacion", e["resultado"], e["ronda"], "f_primera_etapa", e["f_primera_etapa"], e["n"])
        fila("estimacion", e["resultado"], e["ronda"], "diferencia_practica", e["diferencia_practica"], e["n"])
        if e["verdadero"]:
            for clave, valor in e["verdadero"].items():
                fila("estimacion", e["resultado"], e["ronda"], f"verdadero.{clave}", valor, e["n"], "proceso generador")
    if panel["poder"]["estado"] == "listo":
        for r in panel["poder"]["resultados"]:
            for f in r["filas"]:
                detalle = f"R² base {r['r2_base']}; 80 % de poder, α = 0,05"
                fila("poder", r["resultado"], "semana8", "mde_itt_de", f["mde_itt"], f["n"], detalle)
                if f["mde_late"] is not None:
                    fila("poder", r["resultado"], "semana8", "mde_late_de_por_practica", f["mde_late"], f["n"], detalle)
    for a in panel["atricion"]:
        for clave, nombre in (("z1", "Con invitación (Z=1)"), ("z0", "Sin invitación (Z=0)")):
            b = a[clave]
            if b["pequeno"]:
                fila("atricion", nombre, a["ronda"], "", None, None, "grupo pequeño (menos de 10 personas)")
            else:
                fila("atricion", nombre, a["ronda"], "atricion", b["atricion"], b["base"])
    for tipo in ("por_entidad", "por_canal"):
        for g in panel["gemelos"][tipo]:
            if g["pequeno"]:
                fila("gemelos", g["grupo"], "", "", None, None, "grupo pequeño (menos de 10 personas)")
            elif g["gemelo"] is not None:
                fila("gemelos", g["grupo"], "", "similitud", g["similitud"], g["n"], f"gemelo: {g['gemelo']}")
    return salida.getvalue()

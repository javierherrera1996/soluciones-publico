"""GET /v1/sesion/hoy: arma (o lee) el plan del día, marca lo hecho y le da su recompensa a LinUCB (SPEC §8.6).

El plan se arma la primera vez que la persona abre la sesión en el día (hora de Bogotá) y se guarda: todo el día
ve el mismo. Un momento queda hecho con los eventos del día (`app.sesion.hechos`). La primera vez que se ve hecho,
su recompensa es cuánto subió el P(L) de su habilidad desde que se armó el plan, y con ella se actualiza el brazo
de LinUCB de ese juego en ese momento. Nunca se premia con XP.
"""

from collections.abc import Iterable
from datetime import UTC, date, datetime, time, timedelta

from app.esquemas import Perfil
from app.motor.bkt import P_L0, nivel
from app.motor.config import ConfigMotor
from app.motor.dimensiones import ORDEN_DIMENSIONES
from app.motor.selector import Historial, repaso_pendiente
from app.practica.racha import ZONA_BOGOTA, hoy_en_bogota
from app.sesion.esquemas import MomentoSesion, PausaActiva, SesionHoy
from app.sesion.hechos import momentos_hechos
from app.sesion.juegos import JUEGOS, MOMENTOS, RUTA_PAUSA, ruta
from app.sesion.plan import DIMENSION_CONTEXTO, Persona, planear
from app.sesion.repositorio import FilaDominio, FilaPlan, RepositorioSesion

DIAS_RACHA = 31
MOTIVO_PAUSA = "Tu autocuidado todavía está aprendiendo. Una pausa activa de 2 minutos también es parte del servicio."


def dia_en_utc(dia: date) -> tuple[datetime, datetime]:
    """El día `dia` de Bogotá como intervalo [inicio, fin) en UTC."""
    inicio = datetime.combine(dia, time.min, tzinfo=ZONA_BOGOTA)
    return inicio.astimezone(UTC), (inicio + timedelta(days=1)).astimezone(UTC)


def racha(dias: Iterable[date], hoy: date) -> int:
    """Días seguidos con práctica, terminando hoy o ayer (si hoy todavía no practicó)."""
    con_practica = set(dias)
    dia = hoy if hoy in con_practica else hoy - timedelta(days=1)
    cuenta = 0
    while dia in con_practica:
        cuenta += 1
        dia -= timedelta(days=1)
    return cuenta


def _persona(
    repo: RepositorioSesion, perfil: Perfil, servidor_id, dominio: dict[str, FilaDominio], ahora: datetime, cfg: ConfigMotor
) -> Persona:
    hoy = hoy_en_bogota(ahora)
    if servidor_id is None:
        return Persona()
    historial = Historial.desde(repo.historial(servidor_id))
    repasos = {}
    for h, fila in dominio.items():
        dias = repaso_pendiente(fila.dominada_en, historial.ultima_por_habilidad.get(h), ahora, cfg.dias)
        if dias is not None and fila.dominada_en is not None:
            repasos[h] = fila.dominada_en + timedelta(days=dias)
    desde, _ = dia_en_utc(hoy - timedelta(days=DIAS_RACHA))
    _, hasta = dia_en_utc(hoy)
    dias_con_practica = {hoy_en_bogota(e.creado) for e in repo.eventos(perfil.id, desde, hasta)}
    return Persona(
        p_de={h: f.p_dominio for h, f in dominio.items()},
        ultima_de={h: f.actualizado for h, f in dominio.items() if f.actualizado is not None and f.intentos > 0},
        repasos=repasos,
        racha=racha(dias_con_practica, hoy),
        canal=repo.canal(servidor_id),
        reto_anterior=repo.reto_anterior(servidor_id, hoy),
    )


def _plan_de_hoy(
    repo: RepositorioSesion, perfil: Perfil, servidor_id, dominio: dict[str, FilaDominio], dimension_de: dict[str, str],
    ahora: datetime, cfg: ConfigMotor,
) -> dict[str, FilaPlan]:
    hoy = hoy_en_bogota(ahora)
    guardado = repo.plan(servidor_id, hoy) if servidor_id else {}
    if all(m in guardado for m in MOMENTOS):
        return guardado
    brazos = {k: b for k, b in repo.brazos().items() if b.d == DIMENSION_CONTEXTO}
    nuevo = planear(_persona(repo, perfil, servidor_id, dominio, ahora, cfg), dimension_de, brazos, ahora)
    if servidor_id is None:  # sin servidor todavía: el plan no se guarda (se crea con la primera respuesta)
        return {m.momento: FilaPlan(None, m.momento, m.juego, m.habilidad_id, m.motivo, m.contexto, m.p_antes) for m in nuevo}
    repo.guardar_plan(servidor_id, hoy, [m for m in nuevo if m.momento not in guardado])
    return repo.plan(servidor_id, hoy)


def _premiar(repo: RepositorioSesion, fila: FilaPlan, cuando: datetime, p_ahora: float, ahora: datetime) -> None:
    """La primera vez que el momento se ve hecho: recompensa = P(L) ahora − P(L) al armar el plan."""
    if fila.id is None or fila.hecho is not None:
        return
    recompensa = round(p_ahora - fila.p_antes, 4)
    if repo.marcar_hecho(fila.id, cuando, recompensa):
        brazo = repo.brazo_para_actualizar(fila.momento, fila.juego, len(fila.contexto))
        brazo.actualizar(fila.contexto, recompensa)
        repo.guardar_brazo(fila.momento, fila.juego, brazo, ahora)


def sesion_de_hoy(repo: RepositorioSesion, perfil: Perfil, ahora: datetime, cfg: ConfigMotor) -> SesionHoy:
    hoy = hoy_en_bogota(ahora)
    nombres = repo.habilidades()
    dimension_de = {h: d for h, d in repo.dimensiones().items() if d in ORDEN_DIMENSIONES}
    servidor_id = repo.servidor_de(perfil.id)
    dominio = repo.dominio(servidor_id) if servidor_id else {}
    plan = _plan_de_hoy(repo, perfil, servidor_id, dominio, dimension_de, ahora, cfg)

    def p_de(h: str) -> float:
        return dominio[h].p_dominio if h in dominio else P_L0

    inicio, fin = dia_en_utc(hoy)
    hechos = momentos_hechos({m: f.juego for m, f in plan.items()}, repo.eventos(perfil.id, inicio, fin))
    for m, cuando in hechos.items():
        _premiar(repo, plan[m], cuando, p_de(plan[m].habilidad_id), ahora)
    if servidor_id is not None:
        repo.confirmar()

    momentos = []
    for m in MOMENTOS:
        fila = plan[m]
        juego = JUEGOS[fila.juego]
        momentos.append(
            MomentoSesion(
                momento=m,
                juego=fila.juego,
                tipo=juego.tipo,
                habilidad_id=fila.habilidad_id,
                habilidad=nombres.get(fila.habilidad_id, fila.habilidad_id),
                dimension=dimension_de.get(fila.habilidad_id, "tecnica"),
                p_dominio=p_de(fila.habilidad_id),
                motivo=fila.motivo,
                ruta=ruta(fila.juego, fila.habilidad_id, m),
                estado="hecho" if m in hechos else "pendiente",
                xp_doble=m == "bonus",
                cantidad=juego.preguntas,
            )
        )
    pausa = None
    if "autocuidado" in dimension_de and nivel(p_de("autocuidado")) == "aprendiendo":
        pausa = PausaActiva(ruta=RUTA_PAUSA, motivo=MOTIVO_PAUSA)
    return SesionHoy(
        fecha=hoy,
        momentos=momentos,
        hechos=len(hechos),
        total=len(MOMENTOS),
        completa="calentamiento" in hechos and "reto" in hechos,
        pausa_activa=pausa,
    )

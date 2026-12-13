"""El hábito con la base: estado de la persona, su liga, la preferencia D23 y la pausa activa.

Las rutas llaman estas funciones con un `RepositorioGamificacion`; cada una confirma al final lo que escribió.
"""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.esquemas import Perfil
from app.gamificacion.encuesta import ITEMS, estado_encuesta
from app.gamificacion.esquemas import (
    Cupos,
    EncuestaRespuesta,
    EncuestaSalida,
    GamificacionEstado,
    ItemEncuesta,
    JugadorLiga,
    LigaSalida,
    MetaSalida,
    MomentoMeta,
    NivelSalida,
    PausaCompletada,
    PreferenciaLiga,
    RachaSalida,
    ResumenLiga,
    SemanaAnterior,
)
from app.gamificacion.liga import (
    DIVISIONES,
    TAMANO_GRUPO,
    Division,
    Participante,
    Puesto,
    Sintetico,
    cupos,
    division_tras,
    relleno,
    tabla,
    xp_sintetica,
)
from app.gamificacion.reglas import (
    EVENTO_JUEGO,
    MOMENTOS,
    PAUSA_ACTIVA,
    EstadoHabito,
    es_practica,
    estado_habito,
    inicio_del_dia,
    semana_de,
    xp_semana_de,
)
from app.gamificacion.repositorio import FilaLiga, RepositorioGamificacion
from app.practica.racha import hoy_en_bogota

SEMANA = timedelta(days=7)
DIAS_PREVIOS_PARA_RACHA = timedelta(days=5)  # el bonus de racha llega a su tope con 5 días seguidos


def ahora_utc() -> datetime:
    """Dependencia: el instante actual. En pruebas se reemplaza para fijar el reloj."""
    return datetime.now(UTC)


def _alias(perfil: Perfil) -> str:
    return next(iter((perfil.nombre or "").split()), "Servidor")  # como el disparador crear_perfil


# Liga ---------------------------------------------------------------------------------------------------


def _tabla_del_grupo(
    repo: RepositorioGamificacion, fila: FilaLiga, sinteticos: list[Sintetico], ahora: datetime
) -> list[Puesto]:
    """El grupo tal como va en `ahora` (o como cerró, si la semana ya terminó)."""
    division: Division = fila.division  # type: ignore[assignment]
    cierre = inicio_del_dia(fila.semana + SEMANA)
    hasta = min(ahora, cierre)
    miembros = repo.miembros(fila.semana, division, fila.grupo)
    actividades = repo.actividades(
        [m.servidor_id for m in miembros],
        desde=inicio_del_dia(fila.semana) - DIAS_PREVIOS_PARA_RACHA,
        hasta=cierre,
    )
    participantes = [
        Participante(str(m.servidor_id), m.alias, xp_semana_de(actividades.get(m.servidor_id, []), fila.semana), False)
        for m in miembros
    ]
    for s in relleno(sinteticos, fila.semana, division, fila.grupo, TAMANO_GRUPO - len(miembros)):
        participantes.append(Participante(s.clave, s.alias, xp_sintetica(s.clave, fila.semana, division, hasta), True))
    return tabla(participantes, division)


def _cerrar(repo: RepositorioGamificacion, servidor_id: UUID, fila: FilaLiga, sinteticos: list[Sintetico]) -> FilaLiga:
    """Calcula cómo le fue en una semana ya terminada y lo guarda."""
    cierre = inicio_del_dia(fila.semana + SEMANA)
    puestos = _tabla_del_grupo(repo, fila, sinteticos, cierre)
    mio = next((p for p in puestos if p.participante.clave == str(servidor_id)), None)
    resultado = mio.zona if mio else "se_queda"
    posicion = mio.posicion if mio else None
    repo.guardar_resultado(fila.semana, servidor_id, resultado, posicion)
    return replace(fila, resultado=resultado, posicion_final=posicion)


def liga_de_servidor(repo: RepositorioGamificacion, servidor_id: UUID | None, ahora: datetime) -> LigaSalida:
    """La liga de la semana. Si la persona todavía no está en un grupo esta semana, entra: a la división que le
    dejó la semana anterior (o a bronce) y al primer grupo con lugar. No confirma."""
    semana = semana_de(hoy_en_bogota(ahora))
    cierra = inicio_del_dia(semana + SEMANA).astimezone(UTC)
    sinteticos = repo.sinteticos()
    if servidor_id is None or not repo.en_liga(servidor_id):
        return LigaSalida(
            semana=semana, cierra=cierra, participa=False, division=None, grupo=None,
            cupos=Cupos(suben=0, bajan=0), jugadores=[], anterior=None, hay_sinteticos=False,
        )

    previa = repo.membresia_anterior(servidor_id, semana)
    if previa is not None and previa.resultado is None:
        previa = _cerrar(repo, servidor_id, previa, sinteticos)
    fila = repo.membresia(semana, servidor_id)
    if fila is None:
        division = division_tras(previa.division, previa.resultado) if previa else DIVISIONES[0]  # type: ignore[arg-type]
        grupo = repo.grupo_con_lugar(semana, division)
        repo.unirse(semana, servidor_id, division, grupo, ahora)
        fila = FilaLiga(semana, division, grupo)

    puestos = _tabla_del_grupo(repo, fila, sinteticos, ahora)
    division: Division = fila.division  # type: ignore[assignment]
    k = cupos(len(puestos))
    return LigaSalida(
        semana=semana,
        cierra=cierra,
        participa=True,
        division=division,
        grupo=fila.grupo,
        cupos=Cupos(
            suben=k if division != DIVISIONES[-1] else 0,
            bajan=k if division != DIVISIONES[0] and len(puestos) >= 8 else 0,
        ),
        jugadores=[
            JugadorLiga(
                posicion=p.posicion,
                alias=p.participante.alias,
                xp_semana=p.participante.xp_semana,
                soy_yo=p.participante.clave == str(servidor_id),
                sintetico=p.participante.sintetico,
                zona=p.zona,
            )
            for p in puestos
        ],
        anterior=(
            SemanaAnterior(
                semana=previa.semana, division=previa.division, posicion=previa.posicion_final,
                resultado=previa.resultado,
            )
            if previa is not None and previa.resultado is not None
            else None
        ),
        hay_sinteticos=any(p.participante.sintetico for p in puestos),
    )


def liga_de(repo: RepositorioGamificacion, perfil: Perfil, ahora: datetime) -> LigaSalida:
    salida = liga_de_servidor(repo, repo.servidor_de(perfil.id), ahora)
    repo.confirmar()
    return salida


def cambiar_preferencia(
    repo: RepositorioGamificacion, perfil: Perfil, entrada: PreferenciaLiga, ahora: datetime
) -> PreferenciaLiga:
    """D23: aparecer o no en la liga. Quien no aparece sale de su grupo (los demás dejan de verlo)."""
    servidor_id = repo.servidor_de(perfil.id, bloquear=True)
    if servidor_id is None:
        servidor_id = repo.crear_servidor(perfil.id, _alias(perfil))
    repo.guardar_en_liga(servidor_id, entrada.en_liga, ahora)
    repo.confirmar()
    return PreferenciaLiga(en_liga=entrada.en_liga)


# Estado -------------------------------------------------------------------------------------------------


def _salida(habito: EstadoHabito, liga: LigaSalida) -> GamificacionEstado:
    mio = next((j for j in liga.jugadores if j.soy_yo), None)
    return GamificacionEstado(
        xp_total=habito.xp.total,
        xp_semana=habito.xp.semana,
        xp_hoy=habito.xp.hoy,
        nivel=NivelSalida(numero=habito.nivel.numero, xp_desde=habito.nivel.xp_desde, xp_hasta=habito.nivel.xp_hasta),
        racha=RachaSalida(dias=habito.racha.dias, practico_hoy=habito.racha.practico_hoy, record=habito.racha.record),
        meta_diaria=MetaSalida(
            momentos=[MomentoMeta(momento=m, hecho=m in habito.meta.hechos) for m in MOMENTOS],
            hechos=len(habito.meta.hechos),
            total=len(MOMENTOS),
            cumplida=habito.meta.cumplida,
        ),
        liga=ResumenLiga(
            participa=liga.participa,
            division=liga.division,
            posicion=mio.posicion if mio else None,
            jugadores=len(liga.jugadores) or None,
        ),
    )


def _estado(repo: RepositorioGamificacion, servidor_id: UUID | None, ahora: datetime) -> GamificacionEstado:
    hoy = hoy_en_bogota(ahora)
    actividades = repo.actividades([servidor_id]).get(servidor_id, []) if servidor_id else []
    habito = estado_habito(actividades, hoy)
    if servidor_id is not None:
        r = habito.racha
        repo.sincronizar_juego(servidor_id, r.guardada, r.ultima_practica, habito.xp.total, habito.xp.semana)
    return _salida(habito, liga_de_servidor(repo, servidor_id, ahora))


def estado_de(repo: RepositorioGamificacion, perfil: Perfil, ahora: datetime) -> GamificacionEstado:
    """XP, racha, meta diaria, nivel y resumen de la liga. Deja la racha y la XP también en `juego`."""
    salida = _estado(repo, repo.servidor_de(perfil.id), ahora)
    repo.confirmar()
    return salida


# Pausa activa --------------------------------------------------------------------------------------------


def registrar_pausa(
    repo: RepositorioGamificacion, perfil: Perfil, entrada: PausaCompletada, ahora: datetime
) -> GamificacionEstado:
    """La pausa activa no se califica: deja un `juego_completado` sin aciertos y no mueve el BKT.

    Cuenta como práctica de `autocuidado` (el panel la suma en «Juegos más jugados»), pero no como observación del
    motor: una pausa no dice si la persona sabe cuidarse, solo que lo practicó (decisión en SPEC §7.1)."""
    servidor_id = repo.servidor_de(perfil.id, bloquear=True)
    if servidor_id is None:
        servidor_id = repo.crear_servidor(perfil.id, _alias(perfil))
    datos = {
        "juego": PAUSA_ACTIVA,
        "momento": entrada.momento,
        "aciertos": 0,
        "total": 0,
        "habilidades": ["autocuidado"],
        "segundos": entrada.segundos,
    }
    repo.registrar_evento(perfil.id, EVENTO_JUEGO, datos, ahora)
    salida = _estado(repo, servidor_id, ahora)
    repo.confirmar()
    return salida


def _encuesta(repo: RepositorioGamificacion, servidor_id: UUID | None, ahora: datetime) -> EncuestaSalida:
    items = [ItemEncuesta(id=i, texto=t) for i, t in ITEMS]
    if servidor_id is None:
        return EncuestaSalida(pendiente=False, motivo=None, items=items, ultima=None, proxima=None)
    practico = any(es_practica(a) for a in repo.actividades([servidor_id]).get(servidor_id, []))
    e = estado_encuesta(repo.encuestas([servidor_id]).get(servidor_id, []), practico, hoy_en_bogota(ahora))
    return EncuestaSalida(pendiente=e.pendiente, motivo=e.motivo, items=items, ultima=e.ultima, proxima=e.proxima)


def encuesta_de(repo: RepositorioGamificacion, perfil: Perfil, ahora: datetime) -> EncuestaSalida:
    """Si toca mostrar la encuesta de satisfacción laboral: tras la primera sesión y luego cada 4 semanas."""
    return _encuesta(repo, repo.servidor_de(perfil.id), ahora)


def responder_encuesta(
    repo: RepositorioGamificacion, perfil: Perfil, entrada: EncuestaRespuesta, ahora: datetime
) -> EncuestaSalida:
    """Guarda la respuesta (o el «ahora no»). Es voluntaria: los ítems saltados quedan en null."""
    servidor_id = repo.servidor_de(perfil.id, bloquear=True)
    if servidor_id is None:
        servidor_id = repo.crear_servidor(perfil.id, _alias(perfil))
    repo.guardar_encuesta(
        servidor_id, entrada.preparado, entrada.valorado, entrada.satisfecho, entrada.omitida, ahora
    )
    salida = _encuesta(repo, servidor_id, ahora)
    repo.confirmar()
    return salida

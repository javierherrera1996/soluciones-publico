"""Lo que hacen las rutas de confianza, con un `RepositorioConfianza` (o uno en memoria en las pruebas).

Ninguna función confirma la transacción salvo donde se dice: la ruta decide.
"""

from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from uuid import UUID

from app.confianza.config import ConfigConfianza
from app.confianza.emparejamiento import Jugada, elegir_contrapartes, tipo_de_contraparte
from app.confianza.esquemas import (
    Consentimiento,
    DecisionGuardada,
    EntradaDecision,
    EstadoConfianza,
    JuegoDeRonda,
    PendienteConfianza,
    Popup,
    ResultadoConfianza,
    ResultadosConfianza,
    RondaConfianza,
    TextoConsentimiento,
)
from app.confianza.juegos import JUEGOS, XP_POR_FICHA, DecisionInvalida, explicar, pagar, validar_decision
from app.confianza.repositorio import EVENTO_POPUP, EVENTO_POPUP_RESPUESTA, FilaDecision, RepositorioConfianza
from app.confianza.rondas import (
    NOMBRES_RONDA,
    RONDAS,
    calcular_rondas,
    dia_en_bogota,
    inicio_del_dia,
    lista_para_pagar,
    resultado_desde,
)
from app.confianza.textos import CONSENTIMIENTO, NOMBRES_JUEGO, VERSION_CONSENTIMIENTO
from app.errores import ErrorApi
from app.esquemas import Perfil

EVENTO_FICHAS = "fichas_confianza"
MENSAJE_APAGADO = "Los juegos de confianza no están activos en este momento."


def exigir_activos(cfg: ConfigConfianza) -> None:
    if not cfg.confianza_activa:
        raise ErrorApi("NO_DISPONIBLE", MENSAJE_APAGADO)


def _servidor(repo: RepositorioConfianza, perfil: Perfil, crear: bool) -> UUID | None:
    """El servidor de la persona. Con `crear`, si no tiene (un admin que pasó a usuario), lo crea como la práctica."""
    servidor_id = repo.servidor_de(perfil.id, bloquear=crear)
    if servidor_id is None and crear:
        servidor_id = repo.crear_servidor(perfil.id, next(iter((perfil.nombre or "").split()), "Servidor"))
    return servidor_id


# Pago ---------------------------------------------------------------------------------------------


def _pagar(repo: RepositorioConfianza, propia: Jugada, contrapartes: list[Jugada], ahora: datetime) -> bool:
    """Guarda el resultado de `propia` y su bonus de XP. False si ya estaba pagada (otra solicitud llegó antes)."""
    fichas, detalle = pagar(propia.juego, propia.decision, [c.decision for c in contrapartes])
    tipo = tipo_de_contraparte(contrapartes)
    detalle = detalle | {"contraparte": tipo}
    ids = [c.id for c in contrapartes if c.id is not None]
    if not repo.guardar_resultado(propia.id, ids, fichas, detalle, ahora):
        return False
    perfil_id = repo.perfil_de(propia.servidor_id) if propia.servidor_id else None
    if perfil_id is not None:
        datos = {"decision_id": propia.id, "ronda": propia.ronda, "juego": propia.juego, "fichas": fichas,
                 "xp": fichas * XP_POR_FICHA, "contraparte": tipo}
        repo.registrar_evento(perfil_id, EVENTO_FICHAS, datos, ahora)
    return True


def pagar_decisiones(repo: RepositorioConfianza, pendientes: dict[int, str], ahora: datetime) -> int:
    """Empareja y paga las decisiones dadas (id → juego) que estén listas y sin resultado. Idempotente: una decisión
    pagada no se vuelve a pagar. Devuelve cuántos resultados se guardaron, con los de los colegas que se emparejaron
    en los dos sentidos."""
    pagadas_ahora: set[int] = set()
    guardados = 0
    for juego in JUEGOS:
        ids = {id_ for id_, j in pendientes.items() if j == juego}
        if not ids:
            continue
        jugadas = [replace(j, lista=lista_para_pagar(j.creado, ahora, j.es_demo)) for j in repo.jugadas(juego)]
        for propia in sorted((j for j in jugadas if j.id in ids), key=lambda j: (j.creado, j.id)):
            if propia.pagada or not propia.lista or propia.sintetico or propia.id in pagadas_ahora:
                continue
            emparejamiento = elegir_contrapartes(propia, jugadas, ocupadas=pagadas_ahora)
            guardados += _pagar(repo, propia, emparejamiento.contrapartes, ahora)
            pagadas_ahora.add(propia.id)
            for mutua in emparejamiento.mutuas:  # se le paga también al colega, con el mismo grupo
                grupo = [propia, *(c for c in emparejamiento.contrapartes if c is not mutua)]
                guardados += _pagar(repo, mutua, grupo, ahora)
                pagadas_ahora.add(mutua.id)
    return guardados


def pagar_pendientes_de(repo: RepositorioConfianza, servidor_id: UUID, es_demo: bool, ahora: datetime) -> int:
    """El paso que corre al pedir el estado o los resultados: paga lo de la persona que ya esté listo."""
    pendientes = {d.id: d.juego for d in repo.decisiones_de(servidor_id)
                  if d.fichas is None and lista_para_pagar(d.creado, ahora, es_demo)}
    return pagar_decisiones(repo, pendientes, ahora) if pendientes else 0


def pagar_todo(repo: RepositorioConfianza, ahora: datetime) -> int:
    """Para el cron (POST /v1/interno/confianza/emparejar): paga todas las decisiones reales que ya estén listas."""
    pendientes = {p.id: p.juego for p in repo.pendientes() if lista_para_pagar(p.creado, ahora, p.es_demo)}
    return pagar_decisiones(repo, pendientes, ahora) if pendientes else 0


# Estado -------------------------------------------------------------------------------------------


def _consentimiento(version_aceptada: str | None) -> Consentimiento:
    return Consentimiento(
        aceptado=version_aceptada == VERSION_CONSENTIMIENTO,
        version_aceptada=version_aceptada,
        texto=TextoConsentimiento.model_validate(CONSENTIMIENTO),
    )


def _estado(decisiones: list[FilaDecision], version: str | None, es_demo: bool, ahora: datetime) -> EstadoConfianza:
    hechos: dict[str, set[str]] = {r: set() for r in RONDAS}
    listos: dict[str, set[str]] = {r: set() for r in RONDAS}
    for d in decisiones:
        hechos[d.ronda].add(d.juego)
        if d.fichas is not None:
            listos[d.ronda].add(d.juego)
    base = [d.creado for d in decisiones if d.ronda == "base"]
    fecha_base = dia_en_bogota(min(base)) if base else None
    rondas, disponible = calcular_rondas(fecha_base, hechos, dia_en_bogota(ahora), es_demo)
    return EstadoConfianza(
        consentimiento=_consentimiento(version),
        ronda_disponible=disponible,
        pendientes=[j for j in JUEGOS if disponible and j not in hechos[disponible]],
        hechos=[j for j in JUEGOS if disponible and j in hechos[disponible]],
        rondas=[
            RondaConfianza(
                ronda=r.ronda,
                nombre=NOMBRES_RONDA[r.ronda],
                estado=r.estado,
                abre=r.abre,
                juegos=[
                    JuegoDeRonda(juego=j, nombre=NOMBRES_JUEGO[j], hecho=j in hechos[r.ronda],
                                 resultado_listo=j in listos[r.ronda])
                    for j in JUEGOS
                ],
            )
            for r in rondas
        ],
        fichas_totales=sum(d.fichas or 0 for d in decisiones),
        resultados_listos=sum(d.fichas is not None for d in decisiones),
    )


def estado(repo: RepositorioConfianza, perfil: Perfil, ahora: datetime) -> EstadoConfianza:
    """Consentimiento, rondas, juegos pendientes y hechos. Antes paga lo que ya esté listo (y confirma)."""
    servidor_id = _servidor(repo, perfil, crear=False)
    if servidor_id is None:
        return _estado([], None, perfil.es_demo, ahora)
    if pagar_pendientes_de(repo, servidor_id, perfil.es_demo, ahora):
        repo.confirmar()
    return _estado(repo.decisiones_de(servidor_id), repo.consentimiento(servidor_id), perfil.es_demo, ahora)


def aceptar_consentimiento(repo: RepositorioConfianza, perfil: Perfil, version: str, ahora: datetime) -> EstadoConfianza:
    """Guarda que aceptó la versión vigente del texto (y confirma). Otra versión: VALIDACION."""
    if version != VERSION_CONSENTIMIENTO:
        raise ErrorApi("VALIDACION", "El texto cambió. Vuelve a leerlo antes de aceptar.")
    servidor_id = _servidor(repo, perfil, crear=True)
    repo.guardar_consentimiento(servidor_id, version, ahora)
    repo.confirmar()
    return _estado(repo.decisiones_de(servidor_id), version, perfil.es_demo, ahora)


# Decidir ------------------------------------------------------------------------------------------


def _resultado(d: FilaDecision) -> ResultadoConfianza:
    detalle = dict(d.detalle or {})
    contraparte = detalle.pop("contraparte", "colega")
    return ResultadoConfianza(
        ronda=d.ronda, juego=d.juego, nombre=NOMBRES_JUEGO[d.juego], fichas=d.fichas, contraparte=contraparte,
        explicacion=explicar(d.juego, detalle), detalle=detalle, decidido=d.creado, pagado=d.pagado,
    )


def _guardada(d: FilaDecision, es_demo: bool) -> DecisionGuardada:
    return DecisionGuardada(
        ronda=d.ronda, juego=d.juego, decision=d.decision, decidido=d.creado,
        resultado_desde=resultado_desde(d.creado, es_demo),
        resultado=_resultado(d) if d.fichas is not None else None,
    )


def _buscar(decisiones: list[FilaDecision], ronda: str, juego: str) -> FilaDecision | None:
    return next((d for d in decisiones if d.ronda == ronda and d.juego == juego), None)


def decidir(repo: RepositorioConfianza, perfil: Perfil, entrada: EntradaDecision, ahora: datetime) -> DecisionGuardada:
    """Guarda la decisión de un juego (y confirma).

    - Antes hay que aceptar el consentimiento vigente (si no, SIN_PERMISO).
    - Solo en la ronda abierta (si no, VALIDACION). Un juego se decide una vez por ronda: si ya estaba, devuelve
      lo guardado sin cambiar nada (así un reintento del front no falla).
    - La cuenta demo juega cualquier ronda, puede repetir (se reemplaza la decisión) y ve su resultado al instante."""
    try:
        datos = validar_decision(entrada.juego, entrada.decision)
    except DecisionInvalida as e:
        raise ErrorApi("VALIDACION", str(e)) from e
    servidor_id = _servidor(repo, perfil, crear=True)
    if repo.consentimiento(servidor_id) != VERSION_CONSENTIMIENTO:
        raise ErrorApi("SIN_PERMISO", "Antes de jugar, lee y acepta cómo funcionan los juegos.")
    decisiones = repo.decisiones_de(servidor_id)
    existente = _buscar(decisiones, entrada.ronda, entrada.juego)

    if perfil.es_demo:
        if existente is not None:
            repo.reemplazar_decision(existente.id, datos, ahora)
            decision_id = existente.id
        else:
            decision_id = repo.crear_decision(servidor_id, entrada.ronda, entrada.juego, datos, ahora)
        pagar_decisiones(repo, {decision_id: entrada.juego}, ahora)  # la demo ve su resultado al instante
    elif existente is not None:
        return _guardada(existente, es_demo=False)
    else:
        hechos = _estado(decisiones, None, False, ahora)
        if entrada.ronda != hechos.ronda_disponible:
            raise ErrorApi("VALIDACION", "Esa ronda no está abierta ahora.")
        repo.crear_decision(servidor_id, entrada.ronda, entrada.juego, datos, ahora)
    repo.confirmar()
    guardada = _buscar(repo.decisiones_de(servidor_id), entrada.ronda, entrada.juego)
    return _guardada(guardada, perfil.es_demo)


# Resultados ---------------------------------------------------------------------------------------


def resultados(repo: RepositorioConfianza, perfil: Perfil, ahora: datetime) -> ResultadosConfianza:
    """Fichas por juego con una explicación corta, y lo que todavía espera emparejarse. Antes paga lo que ya esté
    listo (y confirma)."""
    servidor_id = _servidor(repo, perfil, crear=False)
    if servidor_id is None:
        return ResultadosConfianza(resultados=[], pendientes=[], fichas_totales=0, xp_bonus=0)
    if pagar_pendientes_de(repo, servidor_id, perfil.es_demo, ahora):
        repo.confirmar()
    orden = {(r, j): (RONDAS.index(r), JUEGOS.index(j)) for r in RONDAS for j in JUEGOS}
    decisiones = sorted(repo.decisiones_de(servidor_id), key=lambda d: orden[(d.ronda, d.juego)])
    pagadas = [d for d in decisiones if d.fichas is not None]
    fichas = sum(d.fichas for d in pagadas)
    return ResultadosConfianza(
        resultados=[_resultado(d) for d in pagadas],
        pendientes=[
            PendienteConfianza(ronda=d.ronda, juego=d.juego, nombre=NOMBRES_JUEGO[d.juego],
                               listo_desde=resultado_desde(d.creado, perfil.es_demo))
            for d in decisiones
            if d.fichas is None
        ],
        fichas_totales=fichas,
        xp_bonus=fichas * XP_POR_FICHA,
    )


# Pop-up aleatorio (D17) e inicio de práctica ------------------------------------------------------


def sortear(repo: RepositorioConfianza, servidor_id: UUID, perfil: Perfil, cfg: ConfigConfianza,
            azar: Callable[[], float], ahora: datetime) -> bool:
    """La Z de la persona. Se sortea una sola vez, la primera vez que entra, con `POPUP_PROBABILIDAD`. La cuenta demo
    siempre queda con Z = 1, para poder mostrar la invitación (no entra al análisis)."""
    z = repo.sorteo(servidor_id)
    if z is None:
        z = repo.guardar_sorteo(servidor_id, perfil.es_demo or azar() < cfg.popup_probabilidad, ahora)
    return z


def ronda_en_curso_hoy(repo: RepositorioConfianza, servidor_id: UUID, ahora: datetime) -> bool:
    """True si hoy (hora de Bogotá) jugó algún juego de una ronda que todavía no termina. Ese día no sale la
    invitación: el instrumento no debe cruzarse con la medición."""
    hoy = dia_en_bogota(ahora)
    filas = repo.decisiones_de(servidor_id)
    hechos: dict[str, set[str]] = {}
    for fila in filas:
        hechos.setdefault(fila.ronda, set()).add(fila.juego)
    return any(dia_en_bogota(f.creado) == hoy and len(hechos[f.ronda]) < len(JUEGOS) for f in filas)


def popup(repo: RepositorioConfianza, perfil: Perfil, cfg: ConfigConfianza, azar: Callable[[], float],
          ahora: datetime) -> Popup:
    """Si hoy toca mostrar la invitación: a quien le tocó Z = 1, máximo una vez al día (hora de Bogotá), y nunca el
    día en que jugó parte de una ronda de confianza sin terminarla. La cuenta demo tiene Z = 1 y no tiene el límite
    diario. Sortea si hace falta (y confirma)."""
    servidor_id = _servidor(repo, perfil, crear=True)
    z = sortear(repo, servidor_id, perfil, cfg, azar, ahora)
    repo.confirmar()
    if not z or ronda_en_curso_hoy(repo, servidor_id, ahora):
        return Popup(mostrar=False)
    if perfil.es_demo:
        return Popup(mostrar=True)
    return Popup(mostrar=not repo.popup_mostrado_desde(perfil.id, inicio_del_dia(dia_en_bogota(ahora))))


def popup_visto(repo: RepositorioConfianza, perfil: Perfil, ahora: datetime) -> None:
    """Exposición: la invitación se mostró (evento `popup_mostrado`); no vuelve a salir hasta mañana. Confirma."""
    servidor_id = _servidor(repo, perfil, crear=True)
    repo.registrar_evento(perfil.id, EVENTO_POPUP, {"pop_up_asignado": repo.sorteo(servidor_id)}, ahora)
    repo.confirmar()


def popup_respuesta(repo: RepositorioConfianza, perfil: Perfil, acepto: bool, ahora: datetime) -> None:
    """Aceptación: qué respondió a la invitación (evento `popup_respuesta`, datos {"acepto": …}). Confirma."""
    _servidor(repo, perfil, crear=True)
    repo.registrar_evento(perfil.id, EVENTO_POPUP_RESPUESTA, {"acepto": acepto}, ahora)
    repo.confirmar()


def inicio_practica(repo: RepositorioConfianza, perfil: Perfil, origen: str, ahora: datetime) -> None:
    """Una fila en `inicios_practica` con su origen (D: práctica efectiva acumulada), y confirma."""
    servidor_id = _servidor(repo, perfil, crear=True)
    repo.crear_inicio(servidor_id, origen, ahora)
    repo.confirmar()

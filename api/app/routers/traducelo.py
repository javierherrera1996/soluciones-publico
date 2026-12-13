"""Tradúcelo claro (HAC-50): una frase difícil de funcionario para reescribir en lenguaje claro en 40 segundos.

- `GET /v1/traducelo/siguiente?habilidad=&momento=`: la frase (sin la versión clara ni los datos obligatorios).
- `POST /v1/traducelo/{frase_id}/respuesta`: el evaluador califica claridad, brevedad y que no se pierdan datos
  (tres lecturas y la mediana), mueve `lenguaje_claro` en el motor y deja el evento `juego_completado`.

Solo para el rol usuario. Sin ANTHROPIC_API_KEY o con el gasto del día agotado, NO_DISPONIBLE; con el tope de la
persona, LIMITE. Una respuesta que llega fuera de tiempo se califica, pero no mueve el motor.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends

from app.agentes import evaluador
from app.agentes.costo import ConfigJuegosIA, config_juegos_ia, inicio_del_dia, tope_traducelo
from app.agentes.esquemas_juegos_ia import FraseTraducelo, Momento, RespuestaTraducelo, TraduceloResultado
from app.agentes.llamada_ia import ErrorIA
from app.agentes.repositorio_juegos_ia import FilaFrase, RepositorioJuegosIA, repositorio_juegos_ia
from app.agentes.servicio_juegos_ia import (
    cerrar_juego,
    cliente_juegos_ia,
    elegir_frase,
    error_de_ia,
    exigir_cliente,
    exigir_cupo,
    servidor_de,
    texto_limpio,
    validar_habilidad,
)
from app.auth import requiere_rol
from app.errores import ErrorApi
from app.esquemas import Perfil
from app.motor.repositorio import RepositorioMotor, repositorio_motor
from app.motor.servicio import ahora_utc

router = APIRouter(prefix="/v1/traducelo", tags=["juegos con IA"])
solo_usuario = requiere_rol("usuario")
JUEGO = "traducelo_claro"
GRACIA_S = 5  # lo que tarda en llegar la respuesta cuando el reloj llega a cero


def _exigir_tope(repo: RepositorioJuegosIA, cfg: ConfigJuegosIA, perfil: Perfil, servidor_id, ahora: datetime) -> None:
    tope = tope_traducelo(cfg, perfil.es_demo)
    if repo.intentos_traducelo_desde(servidor_id, inicio_del_dia(ahora)) >= tope:
        raise ErrorApi(
            "LIMITE",
            f"Hoy ya tradujiste {tope} frases, el máximo del día. Vuelve mañana o sigue con los otros juegos.",
        )


@router.get("/siguiente", response_model=FraseTraducelo)
def siguiente(
    habilidad: str | None = None,
    momento: Momento | None = None,
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioJuegosIA = Depends(repositorio_juegos_ia),
    cliente: Any = Depends(cliente_juegos_ia),
    cfg: ConfigJuegosIA = Depends(config_juegos_ia),
    ahora: datetime = Depends(ahora_utc),
) -> FraseTraducelo:
    """La frase que sigue. Todas entrenan lenguaje claro: `habilidad` solo se valida. Revisa la IA y los topes
    antes de que arranque el reloj."""
    validar_habilidad(habilidad)
    exigir_cliente(cliente)
    exigir_cupo(repo, cfg, ahora)
    servidor_id = repo.servidor_de(perfil.id)
    if servidor_id is not None:
        _exigir_tope(repo, cfg, perfil, servidor_id, ahora)
    frases = repo.frases()
    if not frases:
        raise ErrorApi("NO_ENCONTRADO", "Todavía no hay frases para traducir.")
    veces = repo.veces_por_frase(servidor_id) if servidor_id else {}
    thetas = repo.thetas(servidor_id) if servidor_id else {}
    frase = elegir_frase(frases, veces, thetas)
    return FraseTraducelo(id=frase.id, titulo=frase.titulo, contexto=frase.contexto,
                          frase_funcionario=frase.frase_funcionario, tiempo_s=frase.tiempo_s,
                          habilidades=frase.habilidades, momento=momento)


def _material(frase: FilaFrase, texto: str) -> str:
    datos = "\n".join(f"- {evaluador.como_dato(d)}" for d in frase.datos_obligatorios)
    return "\n\n".join([
        f"<contexto>{evaluador.como_dato(frase.contexto)}</contexto>",
        f"<frase_original>{evaluador.como_dato(frase.frase_funcionario)}</frase_original>",
        f"<datos_obligatorios>\n{datos}\n</datos_obligatorios>",
        f"<version_de_referencia>{evaluador.como_dato(frase.version_clara)}</version_de_referencia>",
        f"<respuesta_de_la_persona>{evaluador.como_dato(texto)}</respuesta_de_la_persona>",
    ])


@router.post("/{frase_id}/respuesta", response_model=TraduceloResultado)
def responder(
    frase_id: str,
    entrada: RespuestaTraducelo,
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioJuegosIA = Depends(repositorio_juegos_ia),
    motor: RepositorioMotor = Depends(repositorio_motor),
    cliente: Any = Depends(cliente_juegos_ia),
    cfg: ConfigJuegosIA = Depends(config_juegos_ia),
    ahora: datetime = Depends(ahora_utc),
) -> TraduceloResultado:
    exigir_cliente(cliente)
    texto = texto_limpio(entrada.texto)
    frase = repo.frase(frase_id)
    if frase is None:
        raise ErrorApi("NO_ENCONTRADO", "No encontramos esa frase.")
    exigir_cupo(repo, cfg, ahora)
    servidor_id = servidor_de(repo, perfil)
    _exigir_tope(repo, cfg, perfil, servidor_id, ahora)
    repo.confirmar()  # guarda el servidor nuevo, si se creó, y suelta la conexión mientras el modelo piensa

    try:
        calificacion = evaluador.evaluar(
            cliente,
            criterios=evaluador.CRITERIOS_TRADUCELO,
            tarea=evaluador.TAREA_TRADUCELO,
            material=_material(frase, texto),
            texto_de_la_persona=texto,
            fuentes=frase.fuentes,
            cfg=cfg,
        )
    except ErrorIA as e:
        raise error_de_ia(repo, perfil, JUEGO, e, ahora) from e

    fuera_de_tiempo = entrada.segundos is not None and entrada.segundos > frase.tiempo_s + GRACIA_S
    ids = [c.id for c in evaluador.CRITERIOS_TRADUCELO]
    criterios_de = {h: ids for h in frase.habilidades}
    aciertos, total, cambios = cerrar_juego(motor, perfil, servidor_id, JUEGO, entrada.momento,
                                            calificacion.criterios, criterios_de, ahora,
                                            mover_motor=not fuera_de_tiempo)
    resultado = TraduceloResultado(
        frase_id=frase.id,
        momento=entrada.momento,
        fuera_de_tiempo=fuera_de_tiempo,
        criterios=[c.como_dict() for c in calificacion.criterios],
        comentario=calificacion.comentario,
        intento_manipulacion=calificacion.intento_manipulacion,
        aciertos=aciertos,
        total=total,
        habilidades=cambios,
        version_clara=frase.version_clara,
        datos_obligatorios=frase.datos_obligatorios,
        problemas=frase.problemas,
        fuentes=frase.fuentes,
    )
    repo.crear_intento(servidor_id, frase.id, texto, entrada.segundos, entrada.momento,
                       resultado.model_dump(mode="json"), ahora)
    repo.registrar_usos(perfil.id, JUEGO, calificacion.usos, ahora)
    repo.confirmar()
    return resultado

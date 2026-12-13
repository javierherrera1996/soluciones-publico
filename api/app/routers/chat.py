"""Chat de escenarios: `POST /v1/chat`. El servidor público cuenta una situación de atención y la IA responde con
pasos cortos y citas verificadas del Manual.

Solo el rol usuario (también la cuenta demo). Con un correo, un teléfono o una cédula en el texto, VALIDACION.
Sin ANTHROPIC_API_KEY o con el gasto del día agotado (`IA_LIMITE_DIARIO_USD`), NO_DISPONIBLE. Con el tope de la
persona (`IA_CHAT_POR_DIA`, 30; `IA_CHAT_POR_DIA_DEMO`, 200), LIMITE. No se guarda el texto: solo el uso en `uso_ia`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends

from app.agentes.costo import MENSAJE_SIN_CUPO, ConfigJuegosIA, config_juegos_ia, hay_cupo, inicio_del_dia
from app.agentes.llamada_ia import ErrorIA
from app.agentes.servicio_juegos_ia import cliente_juegos_ia, exigir_cliente
from app.auth import requiere_rol
from app.chat.esquemas import EntradaChat, RespuestaChat
from app.chat.manual import IndiceManual, indice_manual
from app.chat.repositorio import RepositorioChat, repositorio_chat
from app.chat.servicio import (
    MENSAJE_SIN_CUPO_PERSONA,
    ConfigChat,
    config_chat,
    marcar_reintentos,
    responder,
    revisar_datos_personales,
    tope_chat,
)
from app.errores import ErrorApi
from app.esquemas import Perfil
from app.motor.servicio import ahora_utc

router = APIRouter(prefix="/v1/chat", tags=["chat"])
solo_usuario = requiere_rol("usuario")


@router.post("", response_model=RespuestaChat)
def chatear(
    entrada: EntradaChat,
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioChat = Depends(repositorio_chat),
    cliente: Any = Depends(cliente_juegos_ia),
    cfg_ia: ConfigJuegosIA = Depends(config_juegos_ia),
    cfg: ConfigChat = Depends(config_chat),
    indice: IndiceManual = Depends(indice_manual),
    ahora: datetime = Depends(ahora_utc),
) -> RespuestaChat:
    if entrada.mensajes[-1].rol != "usuario":
        raise ErrorApi("VALIDACION", "El último mensaje tiene que ser tu pregunta.")
    revisar_datos_personales(entrada.mensajes)
    exigir_cliente(cliente)
    desde = inicio_del_dia(ahora)
    if not hay_cupo(repo.gasto_desde(desde), cfg_ia):
        raise ErrorApi("NO_DISPONIBLE", MENSAJE_SIN_CUPO)
    tope = tope_chat(cfg, perfil.es_demo)
    if repo.mensajes_desde(perfil.id, desde) >= tope:
        raise ErrorApi("LIMITE", MENSAJE_SIN_CUPO_PERSONA.format(tope=tope))
    repo.confirmar()  # suelta la conexión mientras la IA piensa

    try:
        respuesta, usos = responder(cliente, indice, entrada.mensajes, cfg_ia, cfg)
    except ErrorIA as e:
        repo.registrar_usos(perfil.id, marcar_reintentos(e.usos), ahora)
        repo.confirmar()
        raise ErrorApi(e.codigo, e.mensaje) from e
    repo.registrar_usos(perfil.id, usos, ahora)
    repo.confirmar()
    return respuesta

"""Rutas del usuario con preguntas y dominio (sprint 3; SPEC §5.1, §7, §8 y §14; contratos/README.md).

Solo el rol usuario: un admin, demo o no, recibe SIN_PERMISO porque no practica. Cada persona ve y escribe solo lo
suyo: su servidor sale de su perfil, nunca de lo que mande el front. El banco del admin va en `preguntas_admin.py`.
"""

from datetime import datetime

from fastapi import APIRouter, Depends, Query

from app.auth import requiere_rol
from app.errores import ErrorApi
from app.esquemas import Perfil
from app.motor.config import ConfigMotor, config_motor
from app.motor.esquemas import Dominio, Fuente, Imagen, Pregunta, RespuestaPregunta, ResultadoPregunta
from app.motor.repositorio import RepositorioMotor, repositorio_motor
from app.motor.servicio import ahora_utc, dominio_de, registrar_respuesta, siguiente_pregunta

router = APIRouter(prefix="/v1", tags=["preguntas"])
solo_usuario = requiere_rol("usuario")


@router.get("/preguntas/siguiente", response_model=Pregunta, response_model_exclude_unset=True)
def pregunta_siguiente(
    habilidad: str | None = Query(
        None,
        pattern=r"^[a-z][a-z0-9_]*$",
        max_length=60,
        description="Opcional: la habilidad que pide la sesión diaria. Va primero si tiene preguntas disponibles.",
    ),
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioMotor = Depends(repositorio_motor),
    ahora: datetime = Depends(ahora_utc),
    cfg: ConfigMotor = Depends(config_motor),
) -> Pregunta:
    """La pregunta aprobada que elige el motor (SPEC §8.3), sin la correcta, la explicación ni las fuentes.
    NO_ENCONTRADO si no hay aprobadas o si por hoy ninguna cumple las reglas del selector. `imagen` solo sale
    cuando la pregunta tiene una. Con `?habilidad=`, prefiere esa habilidad (después de un repaso vencido)."""
    fila = siguiente_pregunta(repo, perfil, ahora, cfg, habilidad)
    imagen = {"imagen": Imagen.model_validate(fila.imagen)} if fila.imagen is not None else {}
    return Pregunta(
        id=fila.id, tipo=fila.tipo, enunciado=fila.enunciado, opciones=fila.opciones,
        habilidad=fila.habilidad_id, curso=fila.curso, **imagen,
    )


@router.post("/preguntas/{pregunta_id}/respuesta", response_model=ResultadoPregunta, response_model_exclude_unset=True)
def responder_pregunta(
    pregunta_id: str,
    entrada: RespuestaPregunta,
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioMotor = Depends(repositorio_motor),
    ahora: datetime = Depends(ahora_utc),
    cfg: ConfigMotor = Depends(config_motor),
) -> ResultadoPregunta:
    """Guarda la respuesta, actualiza el dominio (BKT y Elo) y la dificultad de la pregunta, deja el evento y
    devuelve si acertó, cuál era la correcta, por qué y con qué fuentes."""
    pregunta = repo.pregunta(pregunta_id, bloquear=True)
    if pregunta is None:
        raise ErrorApi("NO_ENCONTRADO", "Esa pregunta no existe o ya no está disponible.")
    if entrada.elegida >= len(pregunta.opciones):
        raise ErrorApi("VALIDACION", "Revisa el campo elegida: esa opción no existe en la pregunta.")
    correcta = registrar_respuesta(repo, perfil, pregunta, entrada.elegida, ahora, cfg)
    repo.confirmar()
    return ResultadoPregunta(
        correcta=correcta,
        indice_correcto=pregunta.correcta,
        explicacion=pregunta.explicacion,
        fuentes=[Fuente.model_validate(f) for f in pregunta.fuentes],
    )


@router.get("/dominio", response_model=Dominio)
def dominio(
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioMotor = Depends(repositorio_motor),
) -> Dominio:
    """Cuánto domina la persona cada habilidad: P(L) del BKT y su nivel (SPEC §8.1)."""
    return dominio_de(repo, perfil.id)

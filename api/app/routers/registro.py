"""Registro de la persona y autorización de datos (Ley 1581 de 2012).

GET  /v1/yo/registro          usuario (también la cuenta demo)  -> registro
PUT  /v1/yo/registro          usuario                           -> registro   (body: registro_entrada)
POST /v1/yo/registro/retirar  usuario                           -> registro

Cada persona lee y escribe solo lo suyo: el perfil sale del token, nunca del body. Un admin recibe SIN_PERMISO.
La constancia (`autorizaciones_datos`) nunca se sobrescribe: autorizar o retirar agrega una fila.

La primera vez que un registro queda completo (nunca había autorizado), se programa el correo de bienvenida como tarea
de fondo (`app/correo/`). Retirar y volver a autorizar no lo repite. Nunca a la cuenta demo ni a dominios reservados.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks, Depends, Request

from app.auth import requiere_rol
from app.correo.envio import Enviador, enviador_correo
from app.errores import ErrorApi
from app.esquemas import Perfil
from app.registro import texto_autorizacion as texto
from app.registro.esquemas import Registro, RegistroEntrada, TextoAutorizacion
from app.registro.repositorio import RepositorioRegistro, UltimaAutorizacion, repositorio_registro

router = APIRouter(prefix="/v1/yo/registro", tags=["registro"])
solo_usuario = requiere_rol("usuario")
LARGO_USER_AGENT = 300
OTRA_ENTIDAD = "Otra entidad"


def ahora_utc() -> datetime:
    """Dependencia: la hora actual. En pruebas se reemplaza."""
    return datetime.now(UTC)


def _vigente(ultima: UltimaAutorizacion | None) -> bool:
    """Autoriza hoy: su última respuesta fue «sí» al texto vigente."""
    return bool(ultima and ultima.acepta and ultima.version_texto == texto.VERSION)


def _user_agent(request: Request) -> str | None:
    valor = (request.headers.get("user-agent") or "").strip()
    return valor[:LARGO_USER_AGENT] or None


def _registro(perfil: Perfil, repo: RepositorioRegistro) -> Registro:
    fila = repo.leer(perfil.id)
    if fila is None:
        raise ErrorApi("NO_ENCONTRADO", "No encontramos tu perfil.")
    ultima = repo.ultima_autorizacion(perfil.id)
    autoriza = _vigente(ultima)
    return Registro(
        nombre=fila.nombre,
        correo=fila.correo,
        entidad=fila.entidad if fila.entidad is not None else perfil.entidad,
        canal=fila.canal,
        autoriza=autoriza,
        version_texto=ultima.version_texto if ultima else None,
        autorizado_en=ultima.creado if ultima else None,
        registro_completo=autoriza and fila.registro_completo_en is not None,
        texto=TextoAutorizacion(
            version=texto.VERSION, responsable=texto.RESPONSABLE, resumen=texto.RESUMEN, completo=texto.TEXTO_COMPLETO
        ),
        entidades=[*repo.entidades(), OTRA_ENTIDAD],
    )


@router.get("", response_model=Registro)
def leer_registro(
    perfil: Perfil = Depends(solo_usuario), repo: RepositorioRegistro = Depends(repositorio_registro)
) -> Registro:
    return _registro(perfil, repo)


@router.put("", response_model=Registro)
def guardar_registro(
    entrada: RegistroEntrada,
    request: Request,
    tareas: BackgroundTasks,
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioRegistro = Depends(repositorio_registro),
    ahora: datetime = Depends(ahora_utc),
    enviador: Enviador = Depends(enviador_correo),
) -> Registro:
    """Guarda nombre, entidad y canal. Si autoriza, exige la versión vigente del texto y marca el registro completo;
    si su respuesta cambia (o el texto es nuevo), agrega una fila a la constancia. La primera vez que el registro
    queda completo, programa el correo de bienvenida; si el correo falla, el registro igual se guarda."""
    fila = repo.leer(perfil.id)
    if fila is None:
        raise ErrorApi("NO_ENCONTRADO", "No encontramos tu perfil.")
    if entrada.entidad and entrada.entidad not in {*repo.entidades(), OTRA_ENTIDAD}:
        raise ErrorApi("VALIDACION", "Escoge tu entidad de la lista.")
    if entrada.autoriza and entrada.version_texto != texto.VERSION:
        raise ErrorApi("VALIDACION", "El texto de la autorización cambió. Léelo de nuevo y vuelve a autorizar.")
    ultima = repo.ultima_autorizacion(perfil.id)
    # Antes de escribir: se lee el estado anterior en esta misma operación.
    primera_vez = entrada.autoriza and fila.registro_completo_en is None and not repo.autorizo_alguna_vez(perfil.id)
    if entrada.autoriza and not _vigente(ultima):
        repo.agregar_autorizacion(perfil.id, texto.VERSION, True, _user_agent(request))
    elif not entrada.autoriza and ultima and ultima.acepta:
        repo.agregar_autorizacion(perfil.id, texto.VERSION, False, _user_agent(request))
    completo_en = (fila.registro_completo_en or ahora) if entrada.autoriza else None
    repo.guardar(perfil.id, entrada.nombre, entrada.entidad, entrada.canal, completo_en)
    repo.confirmar()
    if primera_vez and not perfil.es_demo and enviador.puede_enviar_a(fila.correo):
        tareas.add_task(enviador.enviar_bienvenida, fila.correo, entrada.nombre)
    return _registro(perfil, repo)


@router.post("/retirar", response_model=Registro)
def retirar_autorizacion(
    request: Request,
    perfil: Perfil = Depends(solo_usuario),
    repo: RepositorioRegistro = Depends(repositorio_registro),
) -> Registro:
    """Retira la autorización: agrega una fila con `acepta = false` (si estaba autorizada) y deja el registro
    pendiente. Lo ya guardado no se borra aquí; para suprimir datos, el canal está en el texto."""
    ultima = repo.ultima_autorizacion(perfil.id)
    if ultima and ultima.acepta:
        repo.agregar_autorizacion(perfil.id, texto.VERSION, False, _user_agent(request))
    repo.quitar_completo(perfil.id)
    repo.confirmar()
    return _registro(perfil, repo)

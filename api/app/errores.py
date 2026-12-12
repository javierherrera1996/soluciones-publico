"""Formato único de errores de la API (SPEC §5.2): {"error": {"codigo", "mensaje", "reintentable"}}."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

MENSAJES = {
    "NO_AUTENTICADO": (401, "Tu sesión no es válida o venció. Vuelve a entrar.", False),
    "SIN_PERMISO": (403, "Tu rol no permite hacer esto.", False),
    "NO_ENCONTRADO": (404, "No encontramos lo que buscas.", False),
    "VALIDACION": (422, "Revisa los datos enviados.", False),
    "SESION_CERRADA": (409, "Esta conversación ya terminó.", False),
    "LIMITE": (429, "Vas muy rápido. Espera un momento e intenta de nuevo.", True),
    "LLM_NO_DISPONIBLE": (503, "El ciudadano no respondió a tiempo. Intenta de nuevo.", True),
    "SALIDA_INVALIDA": (502, "No pudimos calificar esta respuesta. Intenta de nuevo.", True),
    # Un servicio del que depende la ruta no está configurado o no responde: la demo (Supabase Auth),
    # la IA sin ANTHROPIC_API_KEY o el envío de push sin las llaves VAPID.
    "NO_DISPONIBLE": (503, "El servicio no está disponible en este momento. Intenta en un momento.", True),
}


class ErrorApi(Exception):
    def __init__(self, codigo: str, mensaje: str | None = None):
        estado, defecto, reintentable = MENSAJES[codigo]
        super().__init__(codigo)
        self.codigo, self.estado, self.mensaje, self.reintentable = codigo, estado, mensaje or defecto, reintentable


def cuerpo(codigo: str, mensaje: str, reintentable: bool) -> dict:
    return {"error": {"codigo": codigo, "mensaje": mensaje, "reintentable": reintentable}}


def registrar(app: FastAPI) -> None:
    @app.exception_handler(ErrorApi)
    async def _error_api(_: Request, e: ErrorApi) -> JSONResponse:
        return JSONResponse(cuerpo(e.codigo, e.mensaje, e.reintentable), status_code=e.estado)

    @app.exception_handler(RequestValidationError)
    async def _validacion(_: Request, e: RequestValidationError) -> JSONResponse:
        primero = e.errors()[0] if e.errors() else {}
        campo = ".".join(str(x) for x in primero.get("loc", [])[1:])
        mensaje = f"Revisa el campo {campo}." if campo else MENSAJES["VALIDACION"][1]
        return JSONResponse(cuerpo("VALIDACION", mensaje, False), status_code=422)

"""Plantilla del correo de bienvenida (SPEC «Correo de bienvenida»). Función pura: no lee configuración ni red.

HTML para clientes de correo: tablas, estilos en línea, ancho máximo de 560 px y sin imágenes externas. El logo es
texto: «Confi» en marino y «App» en azul; los dos pasan AA sobre blanco (15,3:1 y 3,5:1, este como texto grande de
28 px en negrita). El nombre se escapa siempre y solo se usa el primero: los apellidos no hacen falta para saludar.
"""

from dataclasses import dataclass
from html import escape

MARINO = "#001B6B"  # «Conf» del logo y el botón
AZUL = "#3A8DDE"  # «IA» del logo: el #4A9BE8 del Figma da 2,9:1 sobre blanco; este, 3,5:1 (AA para texto grande)
TEXTO = "#1B2B4B"
SECUNDARIO = "#4E5D7A"
LINEA = "#DCE5F2"
FONDO = "#F5F7FC"
SUAVE = "#E6F0FA"
LETRA = "Verdana, Geneva, sans-serif"  # muy legible en pantalla; la recomienda GOV.CO

QUE_ES = (
    "ConfiApp es tu práctica diaria de 5 minutos para atender mejor a la ciudadanía, basada en el Manual de Servicio a "
    "la Ciudadanía."
)
PASOS = (
    ("Haz tu sesión de hoy", "Calentamiento, reto y bonus: unos 5 minutos."),
    (
        "Pregúntale a la IA un caso difícil",
        "Cuéntale una situación de ventanilla, sin datos personales, y practica qué responder.",
    ),
    ("Activa el recordatorio diario", "En Perfil eliges la hora y no pierdes la racha."),
)
BOTON = "Empezar a practicar"
NO_EVALUA = "ConfiApp no evalúa tu desempeño: es para aprender."
PIE_MOTIVO = "Recibes este correo porque creaste tu cuenta en ConfiApp."
PIE_DATOS = (
    "Tratamos tus datos solo según la autorización que diste al registrarte. Puedes revisarla o retirarla cuando "
    "quieras en Perfil, en «Autorización de datos»."
)
PIE_BUZON = "Este buzón no recibe respuestas."


@dataclass(frozen=True)
class Correo:
    asunto: str
    html: str
    texto: str


def primer_nombre(nombre: str | None) -> str | None:
    """«Laura Gómez» → «Laura». Vacío o solo espacios → None."""
    partes = (nombre or "").split()
    return partes[0] if partes else None


def armar_bienvenida(nombre: str | None, app_url: str) -> Correo:
    """Asunto, HTML y texto plano del correo de bienvenida. `nombre` puede venir completo o faltar."""
    primero = primer_nombre(nombre)
    asunto = f"Te damos la bienvenida a ConfiApp, {primero}" if primero else "Te damos la bienvenida a ConfiApp"
    saludo = f"¡Hola, {primero}!" if primero else "¡Hola!"
    return Correo(asunto=asunto, html=_html(saludo, app_url), texto=_texto(saludo, app_url))


def _texto(saludo: str, app_url: str) -> str:
    pasos = "\n".join(f"{i}. {titulo}\n   {detalle}" for i, (titulo, detalle) in enumerate(PASOS, start=1))
    return (
        f"{saludo} Te damos la bienvenida a ConfiApp.\n\n"
        f"{QUE_ES}\n\n"
        f"Tus primeros pasos:\n{pasos}\n\n"
        f"{BOTON}: {app_url}\n\n"
        f"{NO_EVALUA}\n\n"
        "--\n"
        f"{PIE_MOTIVO}\n{PIE_DATOS}\n{PIE_BUZON}\n"
    )


def _paso(numero: int, titulo: str, detalle: str) -> str:
    return f"""
              <tr>
                <td width="40" valign="top" style="padding:0 12px 16px 0;">
                  <div style="width:32px;height:32px;line-height:32px;border-radius:16px;background:{SUAVE};color:{MARINO};font-family:{LETRA};font-size:15px;font-weight:700;text-align:center;">{numero}</div>
                </td>
                <td valign="top" style="padding:0 0 16px 0;font-family:{LETRA};">
                  <p style="margin:0;font-size:16px;line-height:22px;font-weight:700;color:{TEXTO};">{escape(titulo)}</p>
                  <p style="margin:2px 0 0 0;font-size:14px;line-height:20px;color:{SECUNDARIO};">{escape(detalle)}</p>
                </td>
              </tr>"""


def _html(saludo: str, app_url: str) -> str:
    url = escape(app_url, quote=True)
    pasos = "".join(_paso(i, titulo, detalle) for i, (titulo, detalle) in enumerate(PASOS, start=1))
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<title>Te damos la bienvenida a ConfiApp</title>
</head>
<body style="margin:0;padding:0;background:{FONDO};">
  <div style="display:none;max-height:0;overflow:hidden;opacity:0;color:{FONDO};">Tu práctica diaria de 5 minutos ya está lista.</div>
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:{FONDO};">
    <tr>
      <td align="center" style="padding:24px 12px;">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:560px;background:#FFFFFF;border:1px solid {LINEA};border-radius:16px;">
          <tr>
            <td style="padding:28px 28px 8px 28px;font-family:{LETRA};">
              <p style="margin:0;font-size:28px;line-height:32px;font-weight:800;letter-spacing:-0.5px;"><span style="color:{MARINO};">Confi</span><span style="color:{AZUL};">App</span></p>
            </td>
          </tr>
          <tr>
            <td style="padding:16px 28px 0 28px;font-family:{LETRA};color:{TEXTO};">
              <h1 style="margin:0 0 12px 0;font-size:24px;line-height:30px;font-weight:800;color:{TEXTO};">{escape(saludo)} Te damos la bienvenida a ConfiApp.</h1>
              <p style="margin:0 0 24px 0;font-size:16px;line-height:24px;color:{TEXTO};">{escape(QUE_ES)}</p>
              <p style="margin:0 0 12px 0;font-size:13px;line-height:18px;font-weight:700;letter-spacing:0.6px;text-transform:uppercase;color:{SECUNDARIO};">Tus primeros pasos</p>
            </td>
          </tr>
          <tr>
            <td style="padding:0 28px;">
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">{pasos}
              </table>
            </td>
          </tr>
          <tr>
            <td align="left" style="padding:8px 28px 8px 28px;">
              <table role="presentation" cellpadding="0" cellspacing="0" border="0">
                <tr>
                  <td align="center" bgcolor="{MARINO}" style="border-radius:12px;">
                    <a href="{url}" target="_blank" style="display:inline-block;padding:14px 28px;font-family:{LETRA};font-size:17px;line-height:22px;font-weight:700;color:#FFFFFF;text-decoration:none;border-radius:12px;">{BOTON}</a>
                  </td>
                </tr>
              </table>
            </td>
          </tr>
          <tr>
            <td style="padding:8px 28px 0 28px;font-family:{LETRA};">
              <p style="margin:0;font-size:13px;line-height:19px;color:{SECUNDARIO};">Si el botón no abre, copia este enlace: <a href="{url}" style="color:#1463A9;">{url}</a></p>
            </td>
          </tr>
          <tr>
            <td style="padding:20px 28px 28px 28px;font-family:{LETRA};">
              <p style="margin:0;padding:12px 16px;background:{SUAVE};border-radius:12px;font-size:15px;line-height:22px;font-weight:600;color:{TEXTO};">{escape(NO_EVALUA)}</p>
            </td>
          </tr>
        </table>
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:560px;">
          <tr>
            <td style="padding:16px 28px 0 28px;font-family:{LETRA};font-size:12px;line-height:18px;color:{SECUNDARIO};">
              <p style="margin:0 0 6px 0;">{escape(PIE_MOTIVO)}</p>
              <p style="margin:0 0 6px 0;">{escape(PIE_DATOS)}</p>
              <p style="margin:0;">{escape(PIE_BUZON)}</p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>
"""

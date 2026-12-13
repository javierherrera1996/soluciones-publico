"""Texto vigente de la autorización de tratamiento de datos (Ley 1581 de 2012 y Decreto 1377 de 2013).

Cada cambio del texto lleva una `VERSION` nueva: la constancia (`autorizaciones_datos.version_texto`) dice qué
versión aceptó cada persona. Si la versión cambia, el registro vuelve a quedar pendiente hasta que autorice de nuevo.
"""

VERSION = "2026-12-13.3"

RESPONSABLE = "Secretaría General de la Alcaldía Mayor de Bogotá"

RESUMEN = (
    "La Secretaría General de la Alcaldía de Bogotá trata tu nombre, correo, entidad, canal de atención y "
    "resultados de práctica para que practiques, para escribirte sobre tu cuenta y para medir el aprendizaje de forma "
    "agregada. Nunca se usan para evaluar tu desempeño."
)

TEXTO_COMPLETO = f"""Autorización de tratamiento de datos personales · versión {VERSION}

Responsable: {RESPONSABLE}, que administra ConfiApp.

Finalidad: armar tu práctica diaria y medir el aprendizaje de forma agregada (grupos de 10 personas o más) para \
mejorar la formación en servicio a la ciudadanía. Tus resultados no se usan para evaluar tu desempeño laboral ni \
para tomar decisiones sobre tu cargo. También usamos tu correo para escribirte sobre tu cuenta: confirmarla, darte la \
bienvenida y avisarte de cambios en ella. No te enviamos publicidad.

Datos que se tratan: nombre, correo, entidad, canal de atención y resultados de práctica. No se \
pide tu número de documento. Ningún dato personal se envía a los modelos de inteligencia artificial.

Encargados del tratamiento: estos servicios tratan tus datos en nombre del responsable y solo para estas finalidades, \
todos en Estados Unidos: Supabase (base de datos e ingreso a la cuenta), Vercel (alojamiento de la aplicación) y \
Resend (envío de los correos sobre tu cuenta; solo recibe tu primer nombre y tu correo).

Tus derechos: conocer, actualizar, rectificar y suprimir tus datos, y retirar esta autorización cuando quieras \
desde Perfil, sin que eso te impida practicar.

Canal para ejercerlos: escribe desde Perfil («Autorización de datos») o a través de los canales de atención de la \
Secretaría General de la Alcaldía Mayor de Bogotá, indicando que se trata de ConfiApp."""

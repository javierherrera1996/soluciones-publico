"""Proceso generador de los jugadores sintéticos (scripts/sembrar_sinteticos.py), en un solo lugar.

La siembra usa estos efectos para generar los datos y el panel los muestra al lado de lo estimado, solo cuando
todos los datos son sintéticos: así se ve que el método recupera un efecto conocido. No es evidencia de impacto.

Efecto verdadero de **una práctica completada** (un `juego_completado` o una `respuesta_pregunta`) sobre cada
índice (de 0 a 1). La práctica sube una prosocialidad latente, de la que salen la generosidad, la equidad, la
confiabilidad y la cooperación; aparte, sube la confianza neta y el dominio.
"""

EFECTO_PROSOCIALIDAD = 0.003
EFECTO_CONFIANZA_NETA = 0.0035
EFECTO_DOMINIO = 0.006

VERDADERO: dict[str, float] = {
    "prosocialidad": EFECTO_PROSOCIALIDAD,
    "confiabilidad": EFECTO_PROSOCIALIDAD,
    "generosidad": EFECTO_PROSOCIALIDAD,
    "confianza_neta": EFECTO_CONFIANZA_NETA,
    "dominio": EFECTO_DOMINIO,
}

"""Textos de los juegos de confianza (HAC-35): el consentimiento y los nombres. En lenguaje claro: frases cortas.

El consentimiento vive aquí, con su versión, para que la API sepa exactamente qué texto aceptó cada persona
(`consentimientos_confianza.version`). Si el texto cambia, cambia la versión: quien aceptó otra versión vuelve a ver
el consentimiento antes de su siguiente juego.
"""

VERSION_CONSENTIMIENTO = "2026-12-12"

CONSENTIMIENTO = {
    "version": VERSION_CONSENTIMIENTO,
    "titulo": "Antes de jugar: esto es una medición",
    "introduccion": (
        "Son cuatro juegos cortos con fichas. No enseñan ni se califican: nos ayudan a medir la confianza entre "
        "servidores de distintas entidades."
    ),
    "puntos": [
        {
            "titulo": "No es una evaluación",
            "texto": "No hay respuestas buenas ni malas. Nadie usará tus decisiones para calificar tu trabajo.",
        },
        {
            "titulo": "Es voluntario",
            "texto": "Puedes no jugar o parar cuando quieras. No jugar no rompe tu racha ni te quita puntos.",
        },
        {
            "titulo": "Es anónimo",
            "texto": (
                "Juegas con colegas de otras entidades sin saber quiénes son, y ellos no saben quién eres. "
                "La Alcaldía solo ve promedios de grupos de 10 personas o más."
            ),
        },
        {
            "titulo": "Cómo se gana",
            "texto": (
                "Cada juego empieza con 10 fichas. Tus fichas dependen de tu decisión y de la de tus colegas. "
                "Verás el resultado al día siguiente. Cada ficha suma 1 punto de XP, que no cuenta para la liga."
            ),
        },
        {
            "titulo": "Estudio a la vista",
            "texto": (
                "Al azar, a algunas personas la app les hace más invitaciones a practicar. Comparando grupos sabremos "
                "si practicar ayuda a cuidar la confianza. A nadie se le quita nada."
            ),
        },
        {
            "titulo": "En esta demo hay jugadores sintéticos",
            "texto": (
                "Cuando no hay colegas suficientes, juegas con jugadores sintéticos: decisiones simuladas, no de "
                "personas. Siempre te lo decimos en el resultado."
            ),
        },
    ],
    "cuando": "Se juega tres veces: hoy (línea base), en la semana 4 y en la semana 8.",
}

NOMBRES_JUEGO = {
    "dictador": "Reparte",
    "ultimatum": "La oferta",
    "confianza": "Confía y triplica",
    "bienes_publicos": "Fondo común",
}

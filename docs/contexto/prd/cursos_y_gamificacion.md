# Cursos y gamificación por asistencia (propuesta para el PRD)

Sábado 12 de diciembre de 2026, tarde. Sale de la tercera parte de la mentoría (`datos/insumos/Mentoria_Alcaldia_2026-12-12_tercera_parte.md`), de la idea de Javi sobre premiar la asistencia y de los insumos ya ordenados. Es una propuesta: las decisiones están al final, para los cuatro.

Los cursos de ejemplo, con todas sus fuentes, están en `contexto_ia/datos/cursos_ejemplo.json`. Ese archivo lo arma un script que copia el texto exacto de cada fuente y se detiene si no la encuentra.

## Lo que pidió la Alcaldía en la tercera parte

- **Salud mental primero.** Lo que más piden los servidores es "aquí vienen y me tratan mal, denme herramientas". Lo llamaron el pilar más importante, porque atienden la emoción de la gente durante turnos de 8 horas.
- **Hoy enseñan** primeros auxilios psicológicos, inteligencia emocional y manejo de emociones. El material es propio y no está publicado. Quien lo dicta se certificó con un curso de primeros auxilios psicológicos de la Cruz Roja.
- **"El tema queda ahí."** El entrenamiento de los miércoles se olvida si nadie lo refuerza.
- **Quieren ser administradores**, cargar preguntas y repetirlas. Que el instructor cargue un documento y la herramienta saque preguntas les pareció "buenísimo".
- **A los funcionarios de carrera les gusta prepararse para exámenes**: preguntas de 4 o 5 opciones, con puntaje y ranking.

El Manual ya da piso oficial a lo socioemocional. El protocolo de crisis emocional de la ciudadanía dice que hay que aplicar primeros auxilios psicológicos (capítulo III, página 56), y hay protocolos para personas alteradas (páginas 59 a 63) y para la sobrecarga emocional del propio servidor (páginas 57 y 58).

## Lo que piden las hojas oficiales del reto

Las hojas impresas de la Secretaría General (`datos/insumos/Hojas_del_reto_Secretaria_General_2026-12-12.md`) piden:
- Habilidades en **tres grupos**: técnicas, socioemocionales y estratégicas.
- Cuatro **indicadores oficiales**:
  - Satisfacción laboral: variación positiva antes vs. después.
  - Cuidadores recurrentes: % de certificados con logro previo.
  - Recordación a 3 meses: % que retiene aprendizajes clave.
  - Uso activo mensual: % con acceso que usa la herramienta.

Por eso:
- El catálogo se ordena por esos tres grupos.
- La Ruta del Cuidador mide "Cuidadores recurrentes".
- El curso termina con una prueba a los 90 días.
- La satisfacción laboral se pregunta al servidor al entrar y a los 3 meses (D25).

## Cómo es un curso

Cada curso refuerza una sesión real de los miércoles. Así responde a "el tema queda ahí".

1. **Tres lecciones de 5 minutos.** Cada lección es una serie de tarjetas; cada tarjeta, una idea en una frase con su cita debajo ("Manual V3, capítulo III, página 60"). Las mismas tarjetas sirven como diapositivas para la sesión del miércoles.
2. **Un caso del Manual**: los casos prácticos que trae el capítulo III, resumidos.
3. **Un examen de 5 preguntas**, como la prueba oficial de cada sesión, mezclando falso o verdadero con preguntas de 4 opciones. Cada pregunta explica por qué una respuesta es la correcta y de dónde sale. Se aprueba con 4 de 5 (provisional).
4. **Un reto con el ciudadano simulado**, calificado contra las mismas citas.
5. **Repaso a 1, 3 y 7 días**, que el motor del PRD ya tiene. Así se repiten las preguntas, como pidió la Alcaldía.
6. **Prueba a los 90 días** con preguntas del mismo examen. Es el indicador oficial "Recordación a 3 meses: % que retiene aprendizajes clave", de las hojas del reto.

Regla: una tarjeta o una pregunta sin fuente no entra.

## Los cursos de ejemplo

| Curso | Bloque | Habilidad | Refuerza la sesión de 2026 | Fuente |
|---|---|---|---|---|
| Cuando el ciudadano llega alterado | Exploración del SER en el Servicio | Socioemocional | La arquitectura de la contención | Manual, capítulo III, protocolo 2.7 |
| Cuidarme para cuidar | Exploración del SER en el Servicio | Socioemocional | Caminos de Cuidado e Inteligencia; Habilidades para la vida | Manual, capítulo III, protocolo 2.6 |
| Primeros auxilios psicológicos en la ventanilla | Exploración del SER en el Servicio | Socioemocional | La arquitectura de la contención; Servir en la emergencia | Manual, capítulo III, protocolo 2.5, y guía de la OMS de primera ayuda psicológica (2012) |
| Respuestas que cumplen | Gestión de Peticiones Ciudadanas | Técnica | Gestión de peticiones en Lenguaje Claro | Modelo de Seguimiento (los cinco criterios) y reportes de peticiones de octubre a diciembre de 2025 |
| Atender a personas con discapacidad | Protocolos de Servicio a la Ciudadanía | Técnica | Buenas prácticas de accesibilidad; Lengua de Señas Colombiana | Manual, capítulo III, protocolo 1.10 |
| *Falta* | Voces Expertas, Liderazgo en el Servicio o Charlas con Expertos | Estratégica | — | El Manual trae solo dos frases por competencia. Ver D24 |

Por qué estos: tres son socioemocionales porque es lo que más piden; "Respuestas que cumplen" ataca el error que más se repite en los reportes (registrar tarde la respuesta en el sistema: 139 respuestas de octubre a diciembre de 2025); y discapacidad es el asunto con más sesiones en 2026 (13 temas).

## Un curso completo, para leerlo sin abrir el JSON

**Cuando el ciudadano llega alterado**

*Lección 1. Escuchar primero*
- Escuche sin interrumpir, aunque la persona esté alterada, y reconozca lo que siente. (Manual, capítulo III, página 59)
- Deje que se desahogue, incluso si sube la voz. (página 60)
- No lo tome personal: su papel es ayudar a encontrar la solución. (página 60)

*Lección 2. Frases que calman y frases que encienden*
- Diga: "Entiendo su molestia" y "Estoy aquí para ayudarle". (página 60)
- No diga "cálmese", "tranquilo" ni "no grite": empeoran el conflicto. (página 60)
- No discuta quién tiene la razón ni prometa lo que no está en sus manos. (página 60)

*Lección 3. Si la situación escala*
- Pida que lo acompañe un compañero o alguien de seguridad, sin alterar más a la persona; mantenga distancia y no confronte. (página 60)
- Si sigue escalando, diga que necesita ausentarse un momento, pida apoyo y avise a la persona líder del punto. (página 60)
- Caso del Manual: una víctima del conflicto se altera en un Centro de Encuentro al saber que su trámite tarda semanas. (página 62)

*Dos preguntas del examen*
- "Un ciudadano le grita porque su trámite se demoró. ¿Qué le dice primero?" La correcta es "Entiendo su molestia. Estoy aquí para ayudarle"; las otras opciones son "cálmese", "no me grite" y "tranquilo".
- "La persona dice que lo está grabando con el celular. Según el Manual, la Función Pública considera lícitas las grabaciones a empleados públicos en ejercicio de sus funciones." Verdadero (página 63).

*Reto*: en un SuperCADE, un ciudadano lleva dos horas esperando y llega al módulo gritando porque le falta un documento. Quiere que le resuelvan hoy.

## Gamificación: que la gente quiera inscribirse, cursar y aprobar

**El dato de partida.** En 2026, el Power BI cuenta unos 18.300 registros de asistencia para 5.773 servidores: cerca de 3 sesiones por persona, que es justo lo que pide la certificación. Las personas que van a 30 sesiones son la excepción, y hoy las premian con una placa (lo contó Javi; falta saber el umbral).

**La Ruta del Cuidador.** Cada sesión tiene cuatro pasos, y cada paso suma:

| Paso | Por qué suma | Peso (propuesta) |
|---|---|---|
| Inscribirse | Llegar es el primer paso | Bajo |
| Asistir | Es lo que hoy cuenta la Alcaldía | Medio |
| Aprobar la prueba de la sesión | Muestra que algo quedó | Alto |
| Repasar en la app a los 1, 3 y 7 días | Es el refuerzo que dicen que falta | El más alto |

Si solo contara la asistencia, la gente iría por sumar. Por eso pesa más aprobar y repasar.

**Niveles del año (propuesta, a validar con la Secretaría).**
1. Cuidador certificado: 3 sesiones, la regla oficial.
2. 6 sesiones, el doble del promedio.
3. 12 sesiones.
4. El umbral de la placa, cuando la Alcaldía nos lo diga.

Los niveles se pueden mostrar como estrellas sobre la escarapela digital, que la página oficial de Cuidadores ya entrega al certificarse.

**Recordatorios que llevan a inscribirse.**
- En el inicio, una tarjeta "Tu próxima sesión", con tema, fecha y modalidad, y un botón "Inscribirme" que abre la agenda oficial de Cuidadores.
- La sesión sugerida es la del bloque donde la persona tiene menos dominio; el motor del PRD ya sabe cuál es.
- Avisos el día anterior y una hora antes. Después de la sesión: "Aprueba la prueba" y, en los días siguientes, el repaso.
- Los avisos respetan la atención: el Manual pide no usar el celular mientras se atiende.

**Ranking.** Hay dos, y los dos sirven:
- **Individual**, porque a los funcionarios de carrera les gusta competir. Debe ser opcional: el PRD deja fuera de alcance evaluar el desempeño.
- **Por entidad**, con el avance hacia la meta de certificar al 10 % de su equipo (CONPES 42). Así la entidad tiene un motivo para empujar a su gente.

**Para que sea justo.** Cuentan las sesiones virtuales y el curso del Aula del Saber, porque en territorio y en turnos largos no todos pueden ir los miércoles. Según la mentoría, tres sesiones asincrónicas ya alcanzan para graduarse.

## Vista del instructor

- **Calendario.** Carga las sesiones (tema, bloque, fecha y enlace de inscripción). La agenda oficial es un calendario de reservas de Microsoft y no tenemos acceso a sus datos, así que por ahora se carga a mano o desde un Excel que nos pase la Secretaría.
- **De documento a preguntas.** El instructor carga un documento, la IA propone tarjetas y preguntas con su cita, y el instructor las aprueba, las edita o las descarta. Nada llega a los servidores sin aprobación humana.
- **Repetición.** Elige qué preguntas vuelven después de cada miércoles.
- **Avance.** Ve el progreso por dimensión (socioemocional, técnica y casos) en agregados, nunca de grupos de menos de 10 personas.

## Material de la Cruz Roja para las diapositivas

**El curso de la Cruz Roja Colombiana no sirve como material.** Es un curso virtual de pago: 40 horas, 7 módulos, con certificado, a $120.000. Lo vende su unidad de educación (crc.edu.co, "Cursos virtuales"). Sus módulos sí sirven como mapa de temas: conceptos básicos, definición y aplicación, habilidades de quien ayuda, red de apoyo y remisión, enfoque de género y diversidad, emergencias humanitarias y autocuidado.

**Hay tres guías públicas en español:**

| Guía | Qué tiene | Qué se puede hacer con ella |
|---|---|---|
| OMS, War Trauma Foundation y Visión Mundial (2012). *Primera ayuda psicológica: guía para trabajadores de campo* | Es la guía completa: qué es y qué no es, observar, escuchar y conectar, qué decir, cuándo remitir y cómo cuidarse | La OMS se reserva todos los derechos. Sí se puede contar sus ideas con palabras propias y citar la página. Para copiar o traducir su texto hay que pedirle permiso |
| Centro de Apoyo Psicosocial de la Federación Internacional de la Cruz Roja (2018). *PAP, módulo 2: PAP básicos* | Lo mismo, pensado para dictar un taller | Pide escribirle al Centro antes de traducir o adaptar su material |
| Ministerio de Salud (2025). *Orientaciones técnicas para el fortalecimiento de capacidades en Primeros Auxilios Psicológicos* | Guía colombiana de 88 páginas | No trae aviso de derechos. No la hemos leído |

Las dos primeras están en `datos/referencias_pap/`.

**Lo que hicimos.** El curso se apoya primero en el Manual (protocolo 2.5, páginas 56 y 57), que es la norma de los servidores. La guía de la OMS completa lo que el Manual no dice. Cada idea va con palabras propias y con la página de la guía.

**Las diapositivas.** Cada tarjeta del curso es una diapositiva, así que el curso de primeros auxilios psicológicos ya es una presentación de 17 diapositivas en tres partes:

1. **Qué es y qué no es** (5): apoyo humano y práctico; no es terapia ni obliga a contar lo que pasó; se ofrece, no se impone; no hace falta ser psicólogo; cuándo pedir apoyo experto de inmediato.
2. **Observar, escuchar y conectar** (6): los tres pasos, cada paso explicado, y en la ventanilla: espacio privado, sin tocar ni invadir.
3. **Calmar sin empeorar, y cuidarse después** (6): voz baja y una frase de confianza; los pies en el suelo; qué no decir; si no se calma, pedir apoyo y no dejarla sola (Línea 123); descansar y hablar con alguien; si pasa un mes, buscar un profesional.
4. **Cierre**: el caso de Pablo en el SuperCADE Américas (Manual, página 57) y las 5 preguntas.

**Lo mejor sería usar el material de la propia Alcaldía.** La persona que dicta el tema ya armó el suyo y se certificó con la Cruz Roja. Si nos deja usarlo citándola (pregunta 15), el curso sale de su propio material y ella lo aprueba.

## Lo que hoy no se puede, y qué hacer

| Qué | Por qué no | Qué hacer |
|---|---|---|
| Saber quién asistió | La Alcaldía registra la asistencia por cédula, en su formulario o con QR, y la app no ve esos datos | Ver D20 |
| Leer la agenda oficial | Es un calendario de reservas de Microsoft; no tenemos acceso a sus datos | El instructor la carga en la app, o la Secretaría nos pasa un Excel |
| Saber el umbral de la placa | Nadie lo ha dicho | Preguntarlo (pregunta 12) |

## Decisiones nuevas para los cuatro

Siguen la numeración de `aportes_al_prd.md` y `revision_prd_12dic.md`.

| # | Decisión | Opciones |
|---|---|---|
| D20 | Cómo sabe la app que alguien asistió | a) Un código que el instructor muestra al final de la sesión. b) La Secretaría carga la lista de asistencia por cédula (depende de D14). c) La persona lo declara, sin verificar |
| D21 | Niveles y premios | a) Los cuatro niveles de esta propuesta. b) Solo la certificación oficial. c) Los que diga la Secretaría |
| D22 | Quién aprueba las preguntas que propone la IA | a) Siempre un instructor. b) Se publican solas y el instructor revisa una muestra |
| D23 | Ranking individual | a) Abierto para todos. b) Opcional: cada persona decide si aparece. c) Solo ranking por entidad |
| D24 | Habilidades estratégicas | a) Curso de liderazgo para jefes de punto, con el panel de su entidad. b) Curso con las competencias del Manual: trabajo en equipo, adaptación al cambio y aprendizaje continuo. c) Solo anunciar y contar en la Ruta los eventos en vivo |
| D25 | Cómo medir la satisfacción laboral antes y después | a) 3 a 5 preguntas propias. b) Las que ya use la Alcaldía, si tiene. c) Dejarla para el piloto |

## Preguntas para la Secretaría General

Siguen la lista de `aportes_al_prd.md`.

12. ¿Desde cuántas sesiones al año dan la placa?
13. ¿Nos pueden pasar el calendario de sesiones de 2027 en Excel?
14. ¿La prueba de 5 preguntas de cada sesión se podría hacer dentro de la app?
15. ¿Podemos usar en la app el material de primeros auxilios psicológicos que ustedes armaron, citándolos?
16. ¿Ya miden la satisfacción laboral de los servidores? ¿Con qué preguntas?
17. En "Cuidadores recurrentes", ¿qué cuenta como "logro previo"?
18. ¿A dónde lleva el código QR de la hoja "¿Qué es Cuidadores?"?

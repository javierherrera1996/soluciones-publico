# Contexto para la IA que construye Cuidadores Play

Paquete armado el sábado 12 de diciembre de 2026 en la tarde. En el repositorio `soluciones` vive en `docs/contexto/`. Todo lo que hay aquí sale de fuentes públicas u oficiales, o son conteos nuestros sobre ellas, sin datos de personas.

## Qué manda en cada caso

- **`AGENTS.md`, `docs/SPEC.md` y `contratos/`** del repositorio mandan sobre el stack, el código, los formatos, el ingreso y el despliegue. Este paquete no los cambia.
- **El PRD** (`docs/PRD.md`) dice qué se construye: historias, alcance, pantallas y arquitectura.
- **Este paquete** dice con qué datos, con qué nombres y con qué reglas.
- Si el PRD y este paquete no coinciden en un dato de la Alcaldía, usa el de este paquete, que trae su fuente. Si no coinciden en una decisión de producto, no elijas tú: avísale al equipo (ver "Decisiones abiertas").

## Lee en este orden

1. Este archivo, después de `AGENTS.md` y `docs/SPEC.md` del repositorio.
2. `datos/cuidadores_2026_contenido.json`: lo mínimo que la app debe mostrar de la estrategia.
3. `datos/manual_indice.json`: el Manual de Servicio con citas y páginas. De aquí salen los retos y la retroalimentación.
4. `datos/tematicas_cuidadores_2026.md`: los temas reales de las sesiones de 2026.
5. `datos/indicadores/LEEME.md` y sus CSV, solo si tocas el panel.
6. `juegos/GENERAR_CASOS.md`, si vas a hacer los juegos o sus casos. Explica cómo la documentación alimenta los cursos y los juegos, y cómo generar muchos casos.

## Lo que pide la Alcaldía en sus hojas del reto

Son hojas impresas de la Secretaría General, transcritas por el equipo.

**Pregunta del reto:** una herramienta que acompañe a los servidores en su día a día para fortalecer sus habilidades **técnicas, socioemocionales y estratégicas**.

**Lo que se espera de la solución:**
1. Acompañamiento continuo más allá de las sesiones.
2. Ver avance y recibir recomendaciones.
3. Entrenar habilidades en tiempo real, con casos de atención.
4. Comparar resultados.
5. Evidenciar mejora en el servicio.

**Indicadores oficiales: la app los debe poder calcular.** Guarda los eventos que hagan falta desde el primer día.

| Indicador | Definición de la hoja | Qué registrar |
|---|---|---|
| Satisfacción laboral | Variación positiva antes vs. después | Las respuestas del servidor a unas pocas preguntas, al entrar y a los 3 meses (D25) |
| Cuidadores recurrentes | % de certificados con logro previo | Sesiones y logros por persona y por año |
| Recordación a 3 meses | % que retiene aprendizajes clave | El resultado de la prueba de los 90 días, con las mismas preguntas del examen del curso |
| Uso activo mensual | % con acceso que usa la herramienta | Quién tiene acceso y quién usó la app en cada mes |

**Requisitos técnicos:**
- Open source: Python o Node, React o Angular.
- Azure y Office 365.
- Ley 1581, MIPG y CONPES 42.
- "Desarrollo en Kubernetes o Docker": el repositorio ya tiene `api/Dockerfile` y `docker-compose.yml`. Mantenlos funcionando.

El catálogo de cursos se ordena por los tres tipos de habilidad. Hoy no hay ningún curso de habilidades estratégicas (D24).

## Reglas que no se negocian

1. Ningún dato real de una persona: ni nombres, ni cédulas, ni correos, ni teléfonos, ni textos de encuestas. Los ciudadanos simulados y los servidores de ejemplo son inventados, y la app lo dice en pantalla ("Dato de ejemplo").
2. En el MVP no pidas ni guardes la cédula. La Alcaldía cruza todo por cédula, pero cómo identificar al servidor es la decisión D14, todavía abierta.
3. No te conectes al Power BI de la Alcaldía. Es un informe publicado en la web: se puede mirar, pero no consultar por API ni escribir en él. Su página "Servidores" busca por cédula: no la uses.
4. Todo lo que la app enseñe como regla del Manual lleva su cita, sacada de `manual_indice.json`: "Manual V3, capítulo X, página N". Si una regla no está en el índice, no inventes la cita: márcala "sin cita".
5. El panel muestra agregados y no muestra grupos de menos de 10 personas.
6. El puntaje sirve para practicar, no para evaluar el desempeño. El PRD lo deja fuera de alcance y la app lo dice.
7. El Manual pide no usar el celular mientras se atiende: "no contestar o chatear en el celular, ni usar audífonos" (capítulo II, página 11). No diseñes la práctica para el momento de la atención.
8. Al modelo de lenguaje solo le llega el texto del reto, nunca datos personales del servidor.
9. Las llaves van en variables de entorno, nunca en el código, en los logs ni en los commits.
10. El juego por turnos es original, con personajes, nombres y sonidos propios. Nada de Pokémon.
11. Los textos de la app van en lenguaje claro: frases cortas, palabras comunes, una idea por frase.
12. Una tarjeta o una pregunta sin fuente no entra. Las que proponga la IA a partir de un documento quedan en borrador hasta que un instructor las apruebe.

## Nombres oficiales

Úsalos tal cual en pantallas, datos y código.

| Qué | Nombre |
|---|---|
| Estrategia | Cuidadores de la Confianza |
| Quién la lleva | Secretaría General de la Alcaldía Mayor de Bogotá, Dirección Distrital de Calidad del Servicio |
| Ciclos 2026 | 1. RECONOCER el Servicio (marzo a mayo). 2. VIVIR el Servicio (junio a agosto). 3. POTENCIAR el Servicio (septiembre a noviembre) |
| Grupos de habilidades | Habilidades Técnicas, Habilidades Socioemocionales, Habilidades Estratégicas |
| Bloques de sesiones | Protocolos de Servicio a la Ciudadanía; Tendencias de Servicio a la Ciudadanía; Exploración del SER en el Servicio; Comunicación Efectiva y Lenguaje Claro; Gestión de Peticiones Ciudadanas; Voces Expertas en el Servicio; Comunidad de Práctica. Aparte: PreFeria y Feria a tu Servicio, y el Curso Virtual en el Aula del Saber |
| Competencias del Manual (edición de noviembre de 2025) | Orientación a la ciudadanía, Empatía, Resolución de conflictos, Comunicación efectiva, Adaptación al cambio, Trabajo en equipo, Compromiso, Aprendizaje continuo |
| Criterios del índice de calidad de respuestas | Coherencia, Claridad, Calidez, Oportunidad, Manejo del sistema |
| Requisitos para certificarse | Asistir al menos a 3 sesiones y registrar la participación; cuidar activamente la confianza ciudadana; estar vinculado a una entidad del Distrito |
| Canales de atención | Presencial, telefónico (Línea 195) y virtual |
| Documento base | Manual de Servicio a la Ciudadanía del Distrito Capital, versión 3 |

Las habilidades del PRD (empatía, lenguaje claro, manejo de conflicto, gestión de peticiones) y sus criterios (empatía, claridad, solución, plazo) son nombres del equipo, no de la Alcaldía. Cuáles quedan es la decisión D1. Mientras tanto, guárdalos en una tabla o en configuración, nunca escritos a mano en varios archivos.

## Los datos de esta carpeta

| Archivo | Qué trae | Para qué sirve |
|---|---|---|
| `datos/cuidadores_2026_contenido.json` | Textos de la página oficial de Cuidadores 2026: cifras, ciclos, habilidades, requisitos y enlaces. Los campos `nota` son nuestros | Pantalla de la estrategia o del inicio. Es el mínimo que pidió el equipo |
| `datos/manual_indice.json` | 70 entradas del Manual V3 (23 de poblaciones, 14 de situaciones, 10 de canales, 9 de competencias, 4 de lenguaje claro y 10 más), 446 citas con capítulo y página, y 26 casos prácticos | Casos para los retos, retroalimentación con cita y preguntas de prueba |
| `datos/manual_por_pagina.txt` | Texto completo del Manual, edición de noviembre de 2025, página por página | Búsqueda con pgvector, si el evaluador necesita contexto |
| `datos/tematicas_cuidadores_2026.md` | Los 114 temas de las sesiones de 2026, por bloque | Temas para reels, cursos y juegos |
| `datos/cursos_ejemplo.json` | Cursos de ejemplo: lecciones en tarjetas, un caso del Manual, un examen de 5 preguntas y un reto por curso. Cada tarjeta y cada pregunta trae su fuente con el texto exacto | Semilla de la base de datos de cursos y del banco de preguntas. El diseño está en `docs/contexto/prd/cursos_y_gamificacion.md`. No sigue el formato de `contratos/`: para cargarlo hay que convertirlo, en un issue aparte |
| `datos/indicadores/sesiones_cuidadores_2026.csv` | 90 días con sesión: fecha, registros, tema y bloque | Línea de tiempo del programa |
| `datos/indicadores/indice_calidad_respuestas.csv` | Índice de calidad de respuestas por entidad y mes, con incumplimientos por criterio | Panel con datos reales por entidad |
| `datos/indicadores/motivos_incumplimiento.csv` | Por qué una respuesta no cumplió, por entidad y criterio | Casos para retos de gestión de peticiones |
| `datos/indicadores/oportunidad_2026.csv` | Oportunidad de respuesta por entidad | Panel |
| `datos/indicadores/cliente_incognito_2025.csv` | Resultados de cliente incógnito de 2025 | Panel y línea base |
| `datos/indicadores/satisfaccion_2026_por_pregunta.csv` | Satisfacción por canal y pregunta, del 1 de septiembre al 11 de diciembre de 2026 | Panel |
| `datos/indicadores/satisfaccion_2026_presencial_por_punto.csv` | Satisfacción presencial en 75 puntos de atención | Retos por punto de atención, nunca por servidor |
| `datos/indicadores/temas_peticiones_gobierno.csv` | Los 50 temas más comunes de las peticiones a la Secretaría de Gobierno, 2022 a 2026 | Temas reales para los retos con el ciudadano simulado |
| `juegos/semillas_casos.jsonl` | 315 encargos de casos para los 4 juegos del MVP. Cada uno trae juego, canal, perfil, un tema real y las frases exactas del Manual que debe respetar | Generar los casos con `juegos/generar_casos.py`, revisarlos con `juegos/revisar_casos.py` y exportar los aprobados a `contenido/casos/`. Todo explicado en `juegos/GENERAR_CASOS.md` |

Sobre la satisfacción: el equipo usa la regla "puro 5", en la que solo el 5 suma, el 4 es neutro y del 1 al 3 resta. La Alcaldía reporta con otro cálculo. Cuál se muestra es la decisión D16; el CSV trae `pct_5`, `pct_4_y_5` y `pct_1_a_3` para cualquiera de las dos.

## Cifras que puedes poner en pantalla

| Cifra | Fuente |
|---|---|
| 1.600 servidores a certificar en 2026 y meta de 6 % por entidad | Página de Cuidadores |
| 5.773 servidores entrenados en 116 sesiones y 1.621 listos para certificarse, con corte en noviembre de 2026 | Power BI público, leído el 12 de diciembre |
| 3 ciclos y 33 Miércoles de servicio | Página de Cuidadores |
| Una entidad se certifica cuando al menos el 10 % de su equipo de servicio está certificado | CONPES D.C. 42 de 2026, producto 3.2.1 |
| En presencial, entre el 80 % y el 88 % de las calificaciones son 5, según la pregunta | Encuestas de septiembre a diciembre de 2026, cálculo nuestro |

"Un equipo de seis personas que da cerca de 120 sesiones al año" sale del texto del reto: se puede usar como contexto. No pongas "más de 7.000 entrenados" ni "más de 1.000 certificados" como cifras de hoy: son de 2025. Tampoco "menos del 30 % de lo aprendido se aplica": no pudimos verificar la fuente.

## Decisiones abiertas: no las tomes tú

Las decide el equipo de cuatro. Las que dicen "Ya está" las resolvió el repositorio: sigue el SPEC. En las demás, construye lo que dice el PRD hoy y deja la opción en configuración, para poder cambiarla sin reescribir código. El detalle de cada una va en la sección "Entendimiento de la documentación" del PRD.

| # | Tema | Qué construir mientras se decide |
|---|---|---|
| D1 | Nombres de habilidades y criterios | Ya está en el repositorio: las 4 habilidades de la semilla y la rúbrica de `contenido/rubrica.json` (empatía, claridad, solución y plazo) |
| D2 | Edición del Manual | La de noviembre de 2025, que es la del índice |
| D3 | Juegos de confianza entre servidores | Como en el PRD (RF-15), en un módulo que se pueda apagar |
| D4 | Reels hechos con IA | Como en el PRD: cuerpos pregenerados y gancho en vivo |
| D5 | Con qué datos se llena el panel | Datos de ejemplo, marcados como tales |
| D6 | Base del "porcentaje de uso" | Ya está resuelta por la hoja oficial: quienes tienen acceso |
| D7 | En qué momento practica el servidor | Aviso a la hora que el servidor elija (HU-01) |
| D10 | Modelo de lenguaje | Ya está en el SPEC: Claude Haiku 5.5 y Claude Sonnet 5.5, con el SDK de Anthropic |
| D12 | Dónde se despliega la demo | Ya está en el SPEC: Vercel y Supabase. Azure queda como propuesta para producción |
| D14 | Cómo se identifica al servidor | Ya está en el SPEC: entra con Google o Microsoft, sin cédula, y hay dos cuentas demo |
| D16 | Cálculo de la satisfacción | Las dos columnas disponibles |
| D17 | Pop-up aleatorio y cálculo 2SLS | **Decidida el 12-dic por Javier Herrera (PO): se construye.** Mientras se cierran los detalles (HAC-28 y HAC-32): un sorteo por persona, con probabilidad 0,5 en configuración. A quien le toca le llega una invitación extra a practicar: un pop-up al abrir la app y en su recordatorio, si activó avisos. Se guardan el sorteo (Z) y el origen de cada inicio de práctica (`popup_random` o `boton_normal`). El 2SLS y el ITT corren sobre los jugadores sintéticos, marcados como tales, y solo se muestran agregados. Todo se escribe en futuro: es el diseño de evaluación del piloto, no un resultado |
| D20 | Cómo sabe la app que alguien asistió a una sesión | Un código que el instructor muestra al final de la sesión |
| D21 | Niveles del año por sesiones | 3, 6 y 12 sesiones, más un cuarto nivel sin umbral, todo en configuración |
| D22 | Quién aprueba las preguntas que propone la IA | Siempre un instructor |
| D23 | Ranking individual | Opcional: cada persona decide si aparece |
| D24 | Cursos de habilidades estratégicas | Ninguno por ahora: el catálogo deja el grupo listo y vacío |
| D25 | Preguntas de satisfacción laboral | 3 preguntas de ejemplo, marcadas como provisionales y editables por el administrador |
| D26 | Entrar con la cuenta de Office 365 | Ya está en el SPEC: Microsoft entra por Supabase (proveedor `azure`), en el sprint 2 |

Las demás (D8, D9, D11, D13, D15, D18 y D19) no cambian lo que se construye este fin de semana.

## Preguntas abiertas para la Alcaldía

Nadie las ha respondido, salvo la 3. No las respondas tú: haz lo que dice la segunda columna y déjalo fácil de cambiar.

| # | Pregunta | Mientras tanto |
|---|---|---|
| 1 | ¿Qué edición del Manual rige? | Cita la de noviembre de 2025 (D2) |
| 2 | ¿La meta por entidad es el 6 % o el 10 %? | Guarda la meta como parámetro y muestra cada cifra con su fuente |
| 3 | ¿Sobre qué base se calcula el "porcentaje de uso"? | **Resuelta por la hoja oficial:** quienes tienen acceso |
| 4 | ¿Cómo será la evaluación de habilidades desde 2027? ¿La herramienta podría aportar datos? | Nada |
| 5 | ¿Ser cuidador cuenta en la evaluación de desempeño o en algún incentivo? | No lo promete en pantalla. Los puntajes no son evaluación de desempeño |
| 6 | ¿Qué puede abrir un servidor en su puesto, y en qué momento tendría cinco minutos? | Una app web que funcione en celular Android y en computador Windows |
| 7 | ¿El 90,8 % de satisfacción presencial tiene documento público? | No pone esa cifra en pantalla |
| 8 | En las encuestas, ¿qué significan "Inicio de grabado" y "¿Autoriza?"? | No usa esas columnas |
| 9 | ¿La app puede pedir la cédula para cruzarla con la asistencia? | Nada: el SPEC no usa cédula (D14) |
| 10 | ¿Nos pasan las preguntas de las pruebas y el curso del Aula del Saber? | Usa las de `cursos_ejemplo.json`, en un banco que el administrador puede editar |
| 11 | ¿Tienen la dirección de los 75 puntos de atención? | Muestra el panel por punto como lista, sin mapa |
| 12 | ¿Desde cuántas sesiones al año dan la placa? | Deja el cuarto nivel sin umbral, en configuración |
| 13 | ¿Nos pasan el calendario de sesiones de 2027 en Excel? | El administrador carga las sesiones a mano o con un CSV. Las de 2026 sirven de ejemplo, marcadas como tal |
| 14 | ¿La prueba de cada sesión se podría hacer dentro de la app? | El examen de los cursos sirve para eso; nada más |
| 15 | ¿Podemos usar su material de primeros auxilios psicológicos, citándolos? | Usa el curso actual. Todo el contenido es editable |
| 16 | ¿Ya miden la satisfacción laboral de los servidores? ¿Con qué preguntas? | Lo de D25 |
| 17 | En "Cuidadores recurrentes", ¿qué cuenta como "logro previo"? | Guarda el historial de sesiones y logros por persona y año, para calcularlo con cualquier definición |
| 18 | ¿A dónde lleva el código QR de la hoja "¿Qué es Cuidadores?"? | Nada |

## Fuera del MVP

Según la tabla de Alcance del PRD, no se construyen este fin de semana: respuesta por voz, casos por entidad, un reel nuevo por persona cada día, ligas reales, cruce con encuestas y PQRS, calibración con datos reales, inicio de sesión con cuentas de la Alcaldía, los diez juegos adicionales y el Diario de ventanilla.

Las secciones nuevas del PRD tampoco entran en esa tabla. Hasta que el equipo diga otra cosa, no construyas:

- los campos de género y de cuidado del anexo de género (son datos personales);
- ninguna conexión con el Power BI de la Alcaldía.

El pop-up aleatorio y el cálculo 2SLS **sí** se construyen (D17).

## Claude: detalles que rompen el código

- El PRD usa Claude Sonnet 5.5 (`claude-sonnet-5-5`) para el ciudadano simulado y el evaluador, y Claude Haiku 5.5 (`claude-haiku-5-5`) para clasificar y verificar. En Microsoft Foundry se llama con el cliente `AnthropicFoundry` del SDK de Python.
- Precio por millón de tokens: Sonnet 5.5 cuesta USD 2 de entrada y USD 10 de salida; Haiku 5.5 cuesta USD 0,10 y USD 0,50 con entradas de hasta 100.000 tokens. Foundry cobra lo mismo.
- No mandes `temperature`, `top_p` ni `top_k`: con valores distintos a los de fábrica, Sonnet 5.5 y Haiku 5.5 responden con error 400.
- En Sonnet 5.5, `thinking: {type: "disabled"}` da error 400. Para no razonar entre herramientas se usa `{type: "between_tools"}`, o se baja el `effort`.
- En Sonnet 5.5, forzar una herramienta con `tool_choice` de tipo `any` o `tool` da error 400. Para que el evaluador devuelva la rúbrica en JSON, usa salidas estructuradas (`output_config.format`).
- Revisa `stop_reason` antes de leer la respuesta: puede venir `refusal`.

## Fuentes

- Página de Cuidadores de la Confianza 2026: https://secretariageneral.gov.co/node/33347
- Manual de Servicio a la Ciudadanía V3, edición de noviembre de 2025: https://sdmujer.gov.co/sites/default/files/2026-03/manual_servicio_a_la_ciudadania_distrito_capital_v3.pdf
- Revisión del Manual de febrero de 2026: https://secretariageneral.gov.co/sites/default/files/2026-03/Manual_de_servicio_V3.pdf
- CONPES D.C. 42 de 2026: https://www.sdp.gov.co/sites/default/files/decretos-conpes/documento_conpes.pdf y su plan de acción https://www.sdp.gov.co/sites/default/files/decretos-conpes/pa_42_servicio_ciudadania_v1_26.xlsx
- Noticia de los 1.600 certificados: https://secretariageneral.gov.co/noticias/1600-servidores-y-colaboradores-del-distrito-se-certifican-como-cuidadores-de-la-confianza
- Retos del hackathon: https://latamgovtech.com/hackathon/retos
- Cada CSV trae su propia columna `url` o su fuente en `datos/indicadores/LEEME.md`.
- Guía de la OMS *Primera ayuda psicológica: guía para trabajadores de campo* (2012): https://www.who.int/es/publications/i/item/9789241548205. La usa el curso de primeros auxilios psicológicos. La OMS se reserva todos los derechos: cuenta sus ideas con palabras propias, cita la página y no copies su texto en la app.

`armar_cursos.py`, en esta carpeta, vuelve a generar `datos/cursos_ejemplo.json`. Copia el texto exacto de cada fuente y se detiene si no la encuentra. Para el curso de primeros auxilios psicológicos necesita las páginas de la guía de la OMS, que el equipo guarda fuera del repositorio.

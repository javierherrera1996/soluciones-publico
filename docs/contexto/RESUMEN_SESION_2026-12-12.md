# Resumen de la sesión de documentación: sábado 12 de diciembre de 2026

Equipo Soluciones, reto Empleabilidad (Alcaldía de Bogotá, Cuidadores de la Confianza). Javi trabajó con Claude desde el viernes en la noche hasta las 5:30 p. m. del sábado. Su tarea era reunir toda la documentación, sin que faltara nada.

Este documento cuenta qué se pidió, qué salió y dónde quedó. **Nada de esto está decidido:** las decisiones son de los cuatro, y están en la sección 7.

## Para quien va a poner a la IA a construir

1. **El paquete ya está en el repositorio `soluciones`, en `docs/contexto/`.** Va en la rama `docs/contexto-sesion-12dic`, con su pull request; cuando lo unan, queda en `main`. No trae datos personales. `datos/insumos/` y `datos/referencias_pap/` no se suben: son privados.
2. **Qué manda en cada cosa:**
   - `AGENTS.md`, `docs/SPEC.md` y `contratos/`: el stack y el código.
   - El PRD (`docs/PRD.md`): el producto.
   - `docs/contexto/LEEME_PRIMERO.md`: los datos, las reglas y las cifras.
3. **Primer mensaje sugerido:**

   ```
   Vas a construir la app del reto Empleabilidad de la Alcaldía de Bogotá. Antes de escribir código, lee completos AGENTS.md, docs/SPEC.md, docs/PRD.md y docs/contexto/LEEME_PRIMERO.md, y sigue sus reglas. Si chocan en stack o código, manda el SPEC. No tomes ninguna decisión abierta (D1 a D26) ni respondas por tu cuenta las preguntas para la Alcaldía: construye lo que el LEEME dice para "mientras tanto" y déjalo en configuración. Desde el primer día, guarda lo necesario para calcular los cuatro indicadores oficiales. Si algo no está en los documentos, pregúntame en vez de inventarlo.
   ```

4. **Lo que todavía no está decidido** está en la sección 7 (decisiones del equipo) y en la sección 8 (preguntas para la Alcaldía). Cada una dice qué construye la IA mientras tanto.
5. **La entrega es el domingo antes de las 9:50 a. m.** Ver la sección 5.

**Sobre las rutas de este resumen.** Son las de la carpeta de Javi. En el repositorio:
- `contexto_ia/` es `docs/contexto/`.
- `prd/cursos_y_gamificacion.md` y `prd/revision_prd_12dic.md` están en `docs/contexto/prd/`.
- Las hojas del reto están en `docs/contexto/hojas_del_reto.md`.

`prd/aportes_al_prd.md`, `datos/insumos/` y `datos/referencias_pap/` no están en el repositorio, porque citan documentos internos o tienen derechos reservados. Los tiene Javi.

## 1. En corto

- **Documentación completa y con fuente.** Todo lo del reto está en `hackaton/`, y la lista está en `INVENTARIO_EMPLEABILIDAD.md`. Cada cifra dice de dónde sale.
- **Las tres partes de la mentoría** están transcritas, cada una con un resumen.
- **PRD revisado.** Encontramos 35 cosas que el PRD daba por hechas, cada una con su estado y su fuente, y respondimos sus 6 preguntas abiertas.
- **Paquete para la IA que va a construir.** Está en `contexto_ia/`: reglas, nombres oficiales, datos limpios y decisiones pendientes.
- **Cinco cursos de ejemplo** hechos con los insumos, cada frase con su cita. También el diseño de la gamificación por asistencia que propuso Javi.
- **Datos ordenados según las hojas oficiales del reto.** Los cursos van por los tres tipos de habilidad (técnicas, socioemocionales y estratégicas), y cada dato dice cuál de los cuatro indicadores oficiales ayuda a medir (sección 2).
- **Para los cuatro:** quedan 26 decisiones abiertas y 18 preguntas para la Alcaldía, cada una con lo que la IA construye mientras tanto.

## 2. Los datos que vamos a usar

Este orden sale de las hojas impresas del reto que entregó la Secretaría General, transcritas en `datos/insumos/Hojas_del_reto_Secretaria_General_2026-12-12.md`. **Los datos alimentan los cursos, y los cursos se ordenan por los tres tipos de habilidad de Cuidadores.** Además, la app debe medir los cuatro indicadores oficiales que trae la hoja.

**La app lee una sola carpeta: `contexto_ia/datos/`.** Los datos pasan por tres pasos:

1. `datos/insumos/`: lo que dio la Alcaldía, tal cual llegó. Es privado, porque trae nombres y documentos internos. La app nunca lo lee.
2. `datos/empleabilidad/`: los mismos datos ya limpios, con su fuente y sin datos personales.
3. `contexto_ia/datos/`: la copia que usan la app y la IA que construye. Se copia al repositorio como `docs/contexto/`.

### 2.1 Los cursos, por tipo de habilidad

| Habilidad | Temas oficiales (página de Cuidadores) | Cursos de ejemplo | Datos que los alimentan |
|---|---|---|---|
| **Técnicas** | Protocolos de Servicio a la Ciudadanía (Manual V3). Gestión de Peticiones Ciudadanas (respuestas en lenguaje claro) | Respuestas que cumplen. Atender a personas con discapacidad | `manual_indice.json`: protocolos, poblaciones, canales y lenguaje claro. `indicadores/motivos_incumplimiento.csv` e `indicadores/indice_calidad_respuestas.csv`: los errores reales al responder peticiones. `indicadores/temas_peticiones_gobierno.csv`: qué piden de verdad los ciudadanos |
| **Socioemocionales** | Exploración del Ser en el Servicio. Primeros Auxilios Psicológicos | Cuando el ciudadano llega alterado. Cuidarme para cuidar. Primeros auxilios psicológicos en la ventanilla | `manual_indice.json`: capítulo III, protocolos 2.5 a 2.7, con sus casos. Guía de la OMS, que se cita por página y no se copia (`datos/referencias_pap/`) |
| **Estratégicas** | Voces Expertas en el Servicio. Liderazgo en el Servicio. Charlas con Expertos Temáticos | **Ninguno todavía** | Hay poco: el Manual trae dos frases por competencia (trabajo en equipo, adaptación al cambio, aprendizaje continuo), y las sesiones de "Introducción a la Innovación" de la Comunidad de Práctica. Ver D24 |

Para todos los grupos:
- `cursos_ejemplo.json` trae los 5 cursos con su cita. Todavía no sigue el formato de `contratos/`: convertirlo es un issue aparte.
- `tematicas_cuidadores_2026.md` dice a qué sesión de los miércoles refuerza cada curso.

### 2.2 Los cuatro indicadores oficiales y con qué datos se miden

| Indicador | Qué pide la hoja | Cómo lo mediría la app | Con qué datos | Qué falta |
|---|---|---|---|---|
| **Satisfacción laboral** | Variación positiva antes vs. después | Unas pocas preguntas al servidor al entrar y otra vez a los 3 meses | Ninguno: hoy nadie la mide. Las encuestas que tenemos son de satisfacción del ciudadano | Qué preguntas hacer (D25, pregunta 16) |
| **Cuidadores recurrentes** | % de certificados con logro previo | La Ruta del Cuidador cuenta sesiones y logros por persona en el año | `indicadores/sesiones_cuidadores_2026.csv` como base: unos 3 registros por servidor | Saber quién asistió (D14, D20) y qué es "logro previo" (pregunta 17) |
| **Recordación a 3 meses** | % que retiene los aprendizajes clave | Repetir las preguntas del examen de cada curso a los 90 días | Las preguntas de `cursos_ejemplo.json`, cada una con su cita | Agregar el repaso de los 90 días al diseño. Hoy llega hasta los 7 días |
| **Uso activo mensual** | % de quienes tienen acceso que usan la herramienta | Registro de uso de la propia app | Lo genera la app | Nada. Responde D6 |

### 2.3 Lo que se espera de la solución y qué parte lo cumple

| Lo que pide la hoja | Parte de la app | Datos |
|---|---|---|
| Acompañamiento continuo más allá de las sesiones | Cursos que refuerzan cada sesión, recordatorios y repaso | `cursos_ejemplo.json`, `tematicas_cuidadores_2026.md` e `indicadores/sesiones_cuidadores_2026.csv` |
| Ver avance y recibir recomendaciones | Ruta del Cuidador, y la sugerencia del siguiente curso según la habilidad más floja | `cuidadores_2026_contenido.json`: regla de las 3 sesiones, escarapela y enlace de inscripción |
| Entrenar habilidades en tiempo real, con casos de atención | Retos con el ciudadano simulado, calificados con cita | `manual_indice.json` (26 casos prácticos), `indicadores/motivos_incumplimiento.csv` e `indicadores/temas_peticiones_gobierno.csv`. Con qué criterios se califica es D1 |
| Comparar resultados | Panel por entidad y por punto de atención, nunca por servidor | `indicadores/indice_calidad_respuestas.csv`, `oportunidad_2026.csv`, `cliente_incognito_2025.csv`, `satisfaccion_2026_por_pregunta.csv` y `satisfaccion_2026_presencial_por_punto.csv` |
| Evidenciar mejora en el servicio | Los cuatro indicadores, más los índices oficiales de la entidad antes y después | Los mismos del panel. No hay índice de calidad publicado de 2026 |

`cuidadores_2026_contenido.json` también llena la pantalla "¿Qué es Cuidadores?", que es lo mínimo que debe mostrar la herramienta. `manual_por_pagina.txt` sirve para que la IA busque el texto completo del Manual cuando la cita no alcanza.

### 2.4 Requisitos técnicos de la hoja

- **Open source:** Python o Node, React o Angular.
- **Azure y Office 365.** El SPEC ya incluye entrar con Microsoft (sprint 2), y Azure como propuesta para producción. La agenda de Cuidadores ya es un calendario de reservas de Outlook.
- **Ley 1581, MIPG y CONPES 42.** La cédula es dato personal (D14), y los puntajes nunca se muestran por servidor.
- **"Desarrollo en Kubernetes o Docker".** El texto del reto en la web decía que basta con documentarlos; esta hoja dice "desarrollo". El repositorio ya tiene `api/Dockerfile` y `docker-compose.yml`: hay que mantenerlos funcionando.

### 2.5 Lo que no entra a la app

| Dato | Para qué sí sirve | Por qué no entra |
|---|---|---|
| Diagnósticos de 2025 y 2026, y transcripciones de la mentoría | El pitch y el PRD: por qué hace falta la herramienta | Son internos y traen nombres de funcionarios |
| Encuestas de satisfacción en Excel | Ya están resumidas en los dos CSV de satisfacción | Sus textos libres a veces nombran al asesor |
| Las 75.613 peticiones de la Secretaría de Gobierno | Ya están resumidas en sus 50 temas más comunes, que cubren el 98 % | La app no necesita cada petición |
| Guías de primeros auxilios psicológicos (`datos/referencias_pap/`) | El curso de primeros auxilios psicológicos cita sus páginas | La OMS se reserva los derechos |
| Croma, con los trámites de cada entidad | La lista oficial de entidades del Distrito | La Alcaldía no quiere que resumamos trámites |
| Página "Servidores" del Power BI | — | Busca por cédula |

Lo que falta conseguir está en la sección 11.

## 3. Lo que pidió Javi y qué salió

| # | Lo que pidió | Qué salió | Dónde |
|---|---|---|---|
| 1 | Probar Croma (viernes en la noche) | Croma quedó conectada y probada. Sirve para buscar trámites de cada entidad y la lista de entidades del Distrito. No es la base, porque la Alcaldía no quiere que resumamos trámites | `arsenal_de_datos.md`, sección Croma |
| 2 | Trabajar Empleabilidad. ¿Qué rol tengo y cómo lo planeamos? | Plan con la investigación y las fuentes. El rol de Javi es la documentación | `plan_operativo_empleabilidad.md` |
| 3 | El texto del reto | Guardado, con lo que busca el jurado | `plan_operativo_empleabilidad.md` |
| 4 | Las herramientas que recomendaron y el jurado | Ninguna herramienta es obligatoria. Recomendación: Claude sí, Croma poco, Jev solo como prueba, y ni ClickHouse ni MotherDuck, porque el reto prefiere PostgreSQL. El jurado de Empleabilidad, según la página del evento: Ana María Pérez (Secretaría General) y Giovanni Girón (Alcaldía) | Sección 9 de este resumen |
| 5 | Anotar todo. ¿Dónde están los mentores y qué les preguntamos? | Memoria al día y una lista de preguntas para la mentoría | `prd/aportes_al_prd.md` |
| 6 | Ir a un SuperCADE | Los SuperCADE abren el sábado de 8:00 a 12:00. Los más cercanos al Rosario son CAD (Carrera 30 # 25-90) y Calle 13. Los CADE no abren el sábado | — |
| 7 | Preparar el archivo de datos, con los informes mensuales de calidad de la Alcaldía | Índice de calidad de las respuestas por entidad (octubre a diciembre de 2025), motivos de incumplimiento, oportunidad de 2026 y cliente incógnito. No hay índice de calidad publicado de 2026 | `datos/empleabilidad/indicadores/` |
| 8 | Notas y audio de la mentoría | Transcripción automática del audio de 32 minutos y notas de Javi | `datos/insumos/Mentoria_*` |
| 9 | Revisar todos los enlaces y trabajar sobre el PRD | Leídos: CONPES 42, Manual, página de Cuidadores, Power BI y los diagnósticos de 2025 y 2026. El Google Doc del PRD solo se pudo leer, así que los aportes quedaron listos para pegar | `prd/aportes_al_prd.md` |
| 10 | Documentación completa, encuestas de satisfacción, "puro 5" y la página de Cuidadores como mínimo | Inventario completo; satisfacción por canal y por punto, con el % de 5; todo el contenido de la página de Cuidadores, ordenado | `INVENTARIO_EMPLEABILIDAD.md`, `datos/empleabilidad/` |
| 11 | Segunda parte de la mentoría: sesiones entre servidores, "la cédula es todo", temáticas del Power BI | Transcripción con resumen, decisiones D13 a D16 y las 114 temáticas de 2026 | `datos/insumos/`, `datos/empleabilidad/tematicas_cuidadores_2026.md` |
| 12 | PRD actualizado: ordenar insumos para la IA, decir qué damos por hecho, responder las preguntas con fuente, ¿v2 o anexo? | Revisión del PRD y paquete para la IA | `prd/revision_prd_12dic.md`, `contexto_ia/` |
| 13 | Cursos de ejemplo, gamificación por asistencia, tercera parte de la mentoría y "Cruz Roja para diapositivas" | Cinco cursos, la Ruta del Cuidador y guías públicas de primeros auxilios psicológicos | `prd/cursos_y_gamificacion.md`, `contexto_ia/datos/cursos_ejemplo.json` |
| 14 | Organizar los datos que vamos a usar, según las hojas impresas del reto (cursos por habilidad e indicadores oficiales) | Hojas transcritas y datos ordenados por habilidad, indicador y lo que se espera de la solución. Resumen de los temas de las peticiones de Gobierno. Decisiones D24 y D25, y preguntas 16 a 18 | Sección 2, `datos/insumos/Hojas_del_reto_Secretaria_General_2026-12-12.md` |
| 15 | Subir lo descubierto al repositorio del equipo sin tocar `main` | Rama `docs/contexto-sesion-12dic` con su pull request. El paquete se ajustó a lo que ya define el SPEC del repositorio | `docs/contexto/` en el repositorio |
| 16 | Crear los juegos: un archivo para pasar la documentación por un proceso que genere muchos casos, y que diga cómo la documentación alimenta los juegos y los cursos | 315 semillas para los 4 juegos del MVP, un generador con Claude, un revisor automático, 4 casos de ejemplo revisados, formatos propuestos para 3 juegos y 10 preguntas abiertas (J1 a J10) | `contexto_ia/juegos/GENERAR_CASOS.md` |

## 4. Lo más importante que aprendimos

**El reto.**
- El texto dice que la estrategia depende de "un equipo de seis personas que da cerca de 120 sesiones al año". En la mentoría precisaron que la operación la llevan 4 o 5 personas.
- El jurado busca tres cosas:
  - que el servidor practique en su trabajo diario;
  - que las entidades sigan solas y la Alcaldía pueda medir si cambia la atención;
  - que se pueda montar sobre su tecnología: Python o Node, React o Angular, PostgreSQL o MongoDB. Docker, Kubernetes y Azure basta con documentarlos.
- Criterios de calificación: pertinencia 30 %, viabilidad 25 %, impacto 25 % y ejecución 20 %.

**Lo que dijo la Alcaldía en la mentoría.**
- **Piden:**
  - Seguimiento y medición.
  - Recordarle al servidor que practique, porque lo aprendido se olvida ("el tema queda ahí").
  - Saber qué porcentaje usa la herramienta.
  - Protocolos convertidos en ejemplos.
  - Ser administradores que cargan y repiten preguntas. Que el instructor suba un documento y salgan preguntas les pareció "buenísimo".
- **No quieren** que resumamos requisitos de trámites: eso ya está en bogota.gov.co.
- **Salud mental es el pilar más importante.** Lo que más piden los servidores es "aquí vienen y me tratan mal, denme herramientas". Hoy enseñan primeros auxilios psicológicos, inteligencia emocional y manejo de emociones, con material propio que no está publicado.
- **La cédula es la llave.** La asistencia se registra con Forms o QR, va a una base de datos y de ahí al Power BI.
- Con 3 sesiones el servidor se certifica como cuidador; tres sesiones asincrónicas también sirven. Algunas sesiones terminan con una prueba de 5 preguntas de falso o verdadero, que desde 2026 cuenta en el índice de calidad de la entidad.
- Datos prácticos: los puntos atienden de 7:00 a. m. a 4:30 p. m., con computadores Windows y celulares Android. Unas 200 personas de territorio entran por celular. Cuidadores no es obligatorio.

**Las cifras** (fuentes en `contexto_ia/LEEME_PRIMERO.md`).

| Dato | Cifra |
|---|---|
| Servidores entrenados en 2026 (Power BI) | 5.773, en 116 sesiones |
| Listos para certificarse | 1.621 |
| Registros de asistencia | Unos 18.300: cerca de 3 por servidor, lo mismo que pide la certificación |
| Certificados al año | Unos 1.600 |
| Meta de certificación por entidad | La página de Cuidadores dice 6 % y el CONPES 42 dice 10 %. Falta saber cuál rige |
| Encuestas de satisfacción (septiembre al 11 de diciembre de 2026) | Presencial 9.908 respuestas; telefónico 2.276; virtual 793 |

- En presencial el 5 es lo normal. En virtual y en teléfono no: solo el 43 % logró comunicarse con la línea 195.
- Las encuestas no dicen quién atendió, así que con estos datos **no se puede avisarle a un servidor** que tome un curso. Tampoco traen coordenadas, solo el nombre del punto de atención.
- El error que más se repite en las respuestas a peticiones es registrar tarde la respuesta en el sistema: 139 respuestas entre octubre y diciembre de 2025.

**El Manual.**
- Hay dos ediciones llamadas "versión 3": la de noviembre de 2025, que es la que pasaron los mentores, y una revisión de febrero de 2026. Falta saber cuál rige.
- Ya respalda lo socioemocional: el protocolo de crisis emocional pide aplicar primeros auxilios psicológicos (capítulo III, página 56). También tiene protocolos para la persona alterada y para la sobrecarga del servidor.

**Datos del PRD que corregimos.**
- Horas de trabajo no remunerado en Bogotá, según el DANE (ENUT 2024-2025): 6:58 al día las mujeres y 3:41 los hombres. El 7:04 y el 3:30 del PRD no tienen fuente.
- 1,2 millones de mujeres en Bogotá se dedican solo al cuidado. La fuente no dice "más de".
- Reconocer, redistribuir y reducir son objetivos del Acuerdo 893 de 2023, no principios.

## 5. La entrega

- Hay que entregar un video de máximo 2 minutos y el enlace del producto. Nadie presenta en persona.
- **La hora de cierre no cuadra.** La agenda dice domingo a la 1:00 p. m., pero la cuenta regresiva de hack.usecroma.com apunta a las 9:50 a. m. **Recomendación: entregar antes de las 9:50 y confirmarlo con el staff.**
- No se puede traer código hecho antes del evento. El código y los materiales deben ser públicos durante el evento. El repositorio de la app arranca limpio.

## 6. Dónde está cada cosa

| Para | Abre |
|---|---|
| Ver todo lo que hay y lo que falta | `INVENTARIO_EMPLEABILIDAD.md` |
| Lo que pide la Alcaldía, con sus indicadores oficiales | `datos/insumos/Hojas_del_reto_Secretaria_General_2026-12-12.md` |
| Lo que pasó en la mentoría | `datos/insumos/Mentoria_Alcaldia_2026-12-12_*` (tres partes) |
| Revisar o completar el PRD | `prd/aportes_al_prd.md` y `prd/revision_prd_12dic.md` |
| Diseñar cursos y gamificación | `prd/cursos_y_gamificacion.md` |
| Darle contexto a la IA que construye | `contexto_ia/LEEME_PRIMERO.md`. Se copia al repositorio como `docs/contexto/` |
| Los datos que usa la app | `contexto_ia/datos/`, ordenados en la sección 2 |
| Hacer los juegos y generar sus casos | `contexto_ia/juegos/GENERAR_CASOS.md`. En el repositorio es `docs/contexto/juegos/` |

## 7. Decisiones abiertas para los cuatro

Las decide el equipo, no la IA. Seis ya las define el repositorio (D1, D10, D12, D14, D19 y D26): el equipo puede cambiarlas, pero la IA sigue el SPEC. En las demás, la última columna dice qué construye la IA mientras tanto: es provisional y queda en configuración, para cambiarla sin reescribir código. La misma tabla está en `contexto_ia/LEEME_PRIMERO.md`.

| # | Qué hay que decidir | Opciones en | Mientras tanto, la IA construye |
|---|---|---|---|
| D1 | Con qué nombres de habilidades y criterios califica la app | `prd/aportes_al_prd.md` | Ya lo define el repositorio: 4 habilidades en la semilla y la rúbrica de `contenido/rubrica.json` (empatía, claridad, solución y plazo) |
| D2 | Qué edición del Manual citar | `prd/aportes_al_prd.md` | La de noviembre de 2025, que es la del índice |
| D3 | Si los juegos de confianza entre servidores entran en el MVP | `prd/aportes_al_prd.md` | Como en el PRD, en un módulo que se pueda apagar |
| D4 | Si los reels hechos con IA entran en el MVP | `prd/aportes_al_prd.md` | Como en el PRD: cuerpos pregenerados y gancho en vivo |
| D5 | Con qué datos se llena el panel | `prd/aportes_al_prd.md` | Datos de ejemplo, marcados como tales |
| D6 | Cómo se calcula el "porcentaje de uso" | `prd/aportes_al_prd.md` | **Resuelta por la hoja oficial:** el % de quienes tienen acceso que usan la herramienta en el mes |
| D7 | En qué momento del día practica el servidor | `prd/aportes_al_prd.md` | Un aviso a la hora que el servidor elija |
| D8 | Si el autocuidado para el momento difícil entra en el MVP. Después de la tercera parte de la mentoría, es lo más pedido | `prd/aportes_al_prd.md` | Nada aparte: ya hay dos cursos de autocuidado |
| D9 | Si el diario de ventanilla, que convierte una atención real en reto, entra en el MVP | `prd/aportes_al_prd.md` | Nada: el PRD lo deja fuera del MVP |
| D10 | Qué modelo de lenguaje usar | `prd/aportes_al_prd.md` | Ya lo define el SPEC: Claude Haiku 5.5 y Claude Sonnet 5.5 |
| D11 | Si recortamos el alcance para la hackathon | `prd/aportes_al_prd.md` | Lo del PRD, empezando por lo más prioritario |
| D12 | Dónde se despliega la demo | `prd/aportes_al_prd.md` | Ya lo define el SPEC: Vercel y Supabase. Azure queda como propuesta para producción |
| D13 | Cómo serían las sesiones entre servidores | `prd/aportes_al_prd.md` | Nada todavía |
| D14 | Cómo se identifica al servidor (cédula, correo o ninguno) | `prd/aportes_al_prd.md` | Ya lo define el SPEC: entra con Google o Microsoft, sin cédula |
| D15 | Si la app hace la prueba de conocimiento de cada sesión | `prd/aportes_al_prd.md` | Nada aparte: el examen de los cursos ya sirve |
| D16 | Cómo mostrar la satisfacción | `prd/aportes_al_prd.md` | Las dos cifras: % de 5 y % de 4 y 5 |
| D17 | Qué hacer con la sección del método 2SLS | `prd/revision_prd_12dic.md` | **Decidida el 12-dic: se construye.** El pop-up aleatorio y el cálculo 2SLS corren sobre jugadores sintéticos en la demo (ver `LEEME_PRIMERO.md`) |
| D18 | Si se piden datos de género y de cuidado | `prd/revision_prd_12dic.md` | Nada: no se piden |
| D19 | Un solo stack para la demo y para producción | `prd/revision_prd_12dic.md` | Ya lo define el SPEC: Vercel y Supabase en la hackathon, Azure como propuesta para producción |
| D20 | Cómo sabe la app que alguien asistió a una sesión | `prd/cursos_y_gamificacion.md` | Un código que el instructor muestra al final de la sesión |
| D21 | Niveles del año y premios | `prd/cursos_y_gamificacion.md` | 3, 6 y 12 sesiones, más un cuarto nivel sin umbral, todo en configuración |
| D22 | Quién aprueba las preguntas que propone la IA | `prd/cursos_y_gamificacion.md` | Siempre un instructor |
| D23 | Si hay ranking individual | `prd/cursos_y_gamificacion.md` | Opcional: cada persona decide si aparece |
| D24 | Qué hacer con las habilidades estratégicas: un curso de liderazgo para jefes de punto, un curso con las competencias del Manual, o solo contar los eventos en vivo | `prd/cursos_y_gamificacion.md` | El grupo de estratégicas listo y vacío en el catálogo |
| D25 | Cómo medir la satisfacción laboral antes y después: preguntas propias, las de la Alcaldía, o dejarlo para el piloto | `prd/cursos_y_gamificacion.md` | 3 preguntas de ejemplo, marcadas como provisionales y editables por el administrador |
| D26 | Si entrar con la cuenta de Office 365 entra en el MVP. El PRD lo deja fuera, pero la hoja oficial pone Office 365 como requisito | Este resumen | Ya lo define el SPEC: Microsoft entra por Supabase, en el sprint 2 |

## 8. Preguntas abiertas para la Alcaldía

Nadie las ha respondido, salvo la 3. La última columna dice qué hace la IA mientras llega la respuesta. También están en `contexto_ia/LEEME_PRIMERO.md`.

| # | Pregunta | Mientras tanto, la IA |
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

## 9. Recomendaciones de Claude que nadie ha decidido

- **PRD:** hacer una sola v2. La sección vacía "Entendimiento de la documentación" se llena con los aportes, y los datos se corrigen donde aparecen. La sección 2SLS y el anexo de género pasan a un anexo "Evaluación del piloto", escrito en futuro. El contexto de la IA va aparte, en el repositorio.
- **Herramientas:** usar Claude y Croma, probar Jev contra Claude, y no usar ClickHouse ni MotherDuck.
- **La práctica sale de la atención real.** La primera apuesta era una práctica diaria de 5 minutos. Javi la rechazó como única apuesta, porque los servidores ya practican todo el día con los ciudadanos: pidió varias apuestas.
- **Gamificación:** aprobar y repasar deben pesar más que solo asistir. Si solo cuenta asistir, la gente va a sumar y no a aprender.

## 10. Cuidados que no se negocian

- `datos/insumos/` y `datos/referencias_pap/` **no suben al repositorio público**. Traen nombres de funcionarios, documentos internos o material con derechos reservados. Solo van datos agregados.
- No guardar nombres, cédulas ni textos de expedientes. Los textos libres de las encuestas a veces nombran al asesor: no usarlos.
- La cédula es dato personal (Ley 1581 de 2012). Por eso es una decisión abierta (D14). La página "Servidores" del Power BI busca por cédula: no se toca.
- Los puntajes de la app no son evaluación de desempeño, y no se muestran grupos de menos de 10 personas.
- El juego por turnos es original: nada de nombres, criaturas ni sonidos de Pokémon.
- De la guía de la OMS solo se usan las ideas, con palabras propias y citando la página. La OMS se reserva todos los derechos.
- El prototipo va en un proyecto y una base de datos nuevos.
- Todo dato inventado se marca como inventado.
- La llave de Croma no va en documentos: pídansela a Javi.

## 11. Lo que falta conseguir

- La dirección de los 75 puntos de atención, para el mapa.
- El material de las sesiones: diapositivas, guías, preguntas de las pruebas y el curso del Aula del Saber. Nada de eso está publicado.
- Las páginas del Power BI por entidad.
- Las sesiones de 2025, porque el Power BI solo trae las de 2026.
- Leer el diagnóstico del CONPES 42 y las orientaciones de primeros auxilios psicológicos del Ministerio de Salud (2025).

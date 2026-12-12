# Revisión del PRD actualizado (sábado 12 de diciembre, tarde)

Revisé el archivo "PRD_ Cuidadores Play.docx" que bajó Javi, contra las fuentes oficiales, la mentoría y `aportes_al_prd.md`. La lista de supuestos trae todo junto: lo que ya estaba en los aportes y lo nuevo de esta versión (la sección de juegos de confianza con el método 2SLS, la sección de Azure y el anexo de género y cuidado).

## ¿Una v2 del PRD o un anexo aparte?

Recomendación: una sola versión 2 del mismo PRD, más un paquete aparte solo para la IA.

- **El PRD sigue siendo uno.** Si hay dos documentos, se contradicen, y ya pasa dentro del mismo PRD: la tabla de Stack dice Railway y App Service, y la sección de Azure dice Container Apps. La sección "Entendimiento de la documentación" ya existe y está vacía; ahí va lo de `aportes_al_prd.md`, resumido. Los datos que están mal se corrigen donde aparecen, no en un anexo.
- **Lo que no es del MVP va al final, como anexo.** El método 2SLS y el enfoque de género son el diseño del piloto. Juntos en un anexo "Evaluación del piloto", escritos en futuro, no confunden el alcance del fin de semana.
- **La IA constructora no lee el Google Doc.** Lee archivos del repositorio. Por eso su contexto va aparte, en `contexto_ia/`, que se copia al repositorio y se enlaza desde `AGENTS.md`.

Como nuestra cuenta solo puede ver el Google Doc, los cambios los pega Javier o quien lo administre.

## Lo que estamos dando por hecho

Estados: **Confirmado** (la fuente lo dice), **Contradicho** (la fuente dice otra cosa), **Sin verificar** (no encontramos la fuente o no abre), **Supuesto** (es decisión o cálculo del equipo; está bien, pero hay que decirlo).

### Cifras del reto

| # | El PRD dice | Lo que encontramos | Estado |
|---|---|---|---|
| 1 | "Un equipo de seis personas" | Lo dice el texto oficial del [reto](https://latamgovtech.com/hackathon/retos). En la mentoría lo matizaron: las sesiones las diseña un equipo de la Dirección de Calidad del Servicio y la operación la hacen 4 o 5 personas. La nota de bogota.gov.co no da el tamaño del equipo | Confirmado por el reto |
| 2 | "Unas 120 sesiones al año; más de 7.000 entrenados y más de 1.000 certificados a noviembre de 2025" | Las 120 sesiones salen del texto del reto, y en la mentoría dijeron que es la cifra que les permite su capacidad. La [nota de bogota.gov.co](https://bogota.gov.co/mi-ciudad/gestion-publica/alcaldia-mayor-de-bogota-entreno-servidores-publicos-en-lenguaje-claro) (12 de noviembre de 2025) dice "más de 7.000" entrenados y "más de 1.000" certificados. Las cifras de 2026 son otras: 5.773 entrenados en 116 sesiones y 1.621 listos para certificarse (Power BI, corte de noviembre de 2026), y 1.600 certificados de 57 entidades ([noticia del 17 de noviembre](https://secretariageneral.gov.co/noticias/1600-servidores-y-colaboradores-del-distrito-se-certifican-como-cuidadores-de-la-confianza)) | Confirmado, pero son de 2025 |
| 3 | "Menos del 30 % de lo aprendido se aplica en el trabajo" (ATD) | La página de ATD no abre (error 403) y no pudimos verificar la cifra. La Alcaldía tiene su propia evidencia: la Veeduría encontró que las entidades con nota baja tienen protocolos pero no los aplican al atender (citado en un diagnóstico interno de la Alcaldía) | Sin verificar |
| 4 | El servidor "ya hizo la capacitación obligatoria" | Cuidadores es voluntario: el servidor se certifica si asiste a 3 sesiones ([página de Cuidadores](https://secretariageneral.gov.co/node/33347)) | Contradicho |
| 5 | "Practicar poco tiempo dentro de su jornada", en el celular | El Manual pide "no contestar o chatear en el celular, ni usar audífonos" mientras se atiende (capítulo II, página 11). Se puede practicar en la jornada, pero no atendiendo | Hay que precisarlo |
| 6 | La escala de costos usa 7.000 servidores "que ya pasaron por la formación" | 7.000 es el acumulado a 2025. En 2026 hay 5.773 entrenados, la meta es certificar a 1.600 y en la mentoría hablaron de unos 2.000 servidores de atención (cifra aproximada) | Supuesto: conviene recalcular con 1.600 y con 5.773 |
| 7 | Meta "entidades que operan sin el equipo central": [__] | Hay referencia oficial: el CONPES D.C. 42, producto 3.2.1, pide 15 entidades certificadas en 2026, y una entidad se certifica cuando al menos el 10 % de su equipo lo está. La página de Cuidadores dice 6 % | Ya hay con qué llenarlo |

### Medición y juegos de confianza

| # | El PRD dice | Lo que encontramos | Estado |
|---|---|---|---|
| 8 | La sección 2SLS está en pasado: "se activó", "se ejecutaron", "validado con la prueba F de Cragg-Donald > 10" | Nada de eso ha pasado; es un diseño. Un jurado lo puede leer como un resultado inventado, y la IA constructora puede creer que ya existe | Corregir: escribirlo en futuro |
| 9 | Los datos se conectan con "el modelo relacional de Power BI de la Alcaldía", y los controles salen de ese modelo | Ese enlace es un informe publicado en la web: se puede mirar, pero no conectar ni escribir en él. No tenemos acceso a su modelo ni a sus tablas, y su página "Servidores" busca por cédula. Lo que sí se puede: entregar agregados en CSV para que la Alcaldía los cargue en su Power BI | Hoy no se puede |
| 10 | El pop-up aleatorio sirve como instrumento | Para que sirva, el aviso tiene que cambiar cuánto se practica sin cambiar la confianza ni el dominio por otro camino. Eso es un supuesto que hay que escribir; la prueba F no lo comprueba. Además, el servidor debe saber que recibirá avisos al azar como parte de un estudio | Supuesto que falta decir |
| 11 | El evaluador se calibra con una muestra "calificada por el equipo del programa" (Kappa ≥ 0,6) | Supone que el equipo de 4 o 5 personas de la Alcaldía tiene horas para calificar. Nadie lo ha ofrecido | Supuesto: preguntar |
| 12 | "Se envía menos cuando la contraparte es simulada" (Johnson y Mislin, 2011) | Es un metaanálisis de 162 réplicas. El [resumen](https://econpapers.repec.org/RePEc:eee:joepsy:v:32:y:2011:i:5:p:865-889) dice que el monto cambia cuando la contraparte es simulada, pero no dice si sube o baja | Sin verificar la dirección: leer el artículo o quitar "menos" |
| 13 | Los juegos de confianza entre servidores son imprescindibles (RF-15) | La Alcaldía define la confianza como la del ciudadano hacia la institución. Es la decisión D3 | En discusión |

### Producto

| # | El PRD dice | Lo que encontramos | Estado |
|---|---|---|---|
| 14 | Habilidades: empatía, lenguaje claro, manejo de conflicto y gestión de peticiones. Criterios: empatía, claridad, solución y plazo | Son nombres nuestros. El Manual tiene 8 competencias, el índice de calidad usa coherencia, claridad, calidez, oportunidad y manejo del sistema, y Cuidadores agrupa en técnicas, socioemocionales y estratégicas (D1) | Supuesto |
| 15 | Un reel hecho con IA cada día | En la mentoría pidieron protocolos en ejemplos y recordatorios; nadie pidió video (D4) | Supuesto |
| 16 | El modelo de datos no tiene cédula | En la Alcaldía "la cédula es todo": con ella cruzan la asistencia (D14) | Abierto |
| 17 | El panel muestra el dominio por habilidad | En la mentoría pidieron porcentaje de uso y compartir resultados (D5 y D6) | Falta en el PRD |
| 18 | La satisfacción ciudadana queda "fuera del MVP" | Ya tenemos agregados de las encuestas por punto de atención (septiembre a diciembre de 2026) y el índice de calidad por entidad. Pueden ser la línea base desde ya | Oportunidad |

### Técnica y costos

| # | El PRD dice | Lo que encontramos | Estado |
|---|---|---|---|
| 19 | La tabla de Stack dice Railway para la hackathon y App Service en producción; la sección de Azure dice Container Apps desde la primera versión, con Railway de respaldo | El PRD se contradice. Además, en la mentoría dijeron que su arquitectura es Kubernetes. Propuesta: Container Apps en las dos tablas, y una línea que diga que las mismas imágenes de contenedor pasan a Kubernetes (AKS) | Contradicho |
| 20 | Precios de Sonnet 5.5, Haiku 5.5 y Opus 5.5 | Por millón de tokens: Opus 5.5 cuesta USD 4 de entrada y 20 de salida; Sonnet 5.5, USD 2 y 10; Haiku 5.5, USD 0,10 y 0,50 (con entradas de hasta 100.000 tokens). Foundry cobra lo mismo. Las proporciones de la tabla del PRD cuadran: Opus cuesta el doble que Sonnet y Haiku cerca de 1/17. Los tokens por sesión son estimación del equipo | Confirmado |
| 21 | Claude en Microsoft Foundry, facturado en Azure | Disponible para todos desde el 29 de junio de 2026, con facturación de Azure ([anuncio](https://claude.com/changelog/claude-in-microsoft-foundry-generally-available)). La página solo menciona una zona de datos en Estados Unidos, así que los textos se procesarían fuera de Colombia: al modelo no le pueden llegar datos personales | Confirmado, con una condición |
| 22 | Azure Managed Redis | Azure Cache for Redis no acepta clientes nuevos desde el 1 de abril de 2026 y el reemplazo es Managed Redis ([Microsoft](https://techcommunity.microsoft.com/blog/azure-managed-redis/azure-cache-for-redis-retirement-what-to-know-and-how-to-prepare/4458721)) | Confirmado |
| 23 | PostgreSQL flexible con pgvector | Sí trae pgvector; hay que agregarlo a la lista de extensiones permitidas ([Microsoft](https://learn.microsoft.com/en-us/azure/postgresql/extensions/how-to-use-pgvector)) | Confirmado |
| 24 | Remotion: USD 0,01 por video, mínimo USD 100 al mes, obligatorio para organizaciones de más de 3 personas | Confirmado en su [página de precios](https://www.remotion.dev/docs/license/pricing): la licencia gratis es para personas y empresas de hasta 3 personas. No menciona excepción para gobierno. Ojo: el equipo es de 4; si un equipo de hackathon cuenta como empresa no está claro | Confirmado |
| 25 | TRM de COP 3.486 el 10 de diciembre de 2026 | La página citada dice 3.486,37. La fuente oficial de la TRM es la Superintendencia Financiera; si alguien pregunta, mejor citar esa | Confirmado |
| 26 | Nano Banana 3, Veo 3.1 Lite, Kling, HeyGen, ElevenLabs v4 y Turbo, GPT-6 Luna, con sus precios | No los verificamos | Sin verificar |
| 27 | Infraestructura de USD 160 al mes en el piloto y USD 500 a escala | El PRD ya dice que es estimación del equipo, para validar con la calculadora de Azure | Supuesto declarado |

### Calendario

| # | El PRD dice | Lo que encontramos | Estado |
|---|---|---|---|
| 28 | Los horarios suponen que la entrega cierra el domingo a las 9:50 a. m. | Las dos horas aparecen, cada una en una página. La agenda de [latamgovtech.com/hackathon](https://latamgovtech.com/hackathon) y su página de retos dicen cierre de entregas a las 13:00, con la ventana para grabar el pitch a las 10:30. La plataforma de entrega [hack.usecroma.com](https://hack.usecroma.com) tiene una cuenta regresiva que termina el domingo a las 9:50 a. m. | En conflicto: confirmar con la organización y, mientras tanto, entregar antes de las 9:50 a. m. |
| 29 | CP-1 a CP-5 van el "sábado en la mañana" | Las reglas no dejan escribir código antes del inicio, el sábado a la 1:00 p. m. | Contradicho: pasarlos a la tarde |

### Anexo de género y cuidado

| # | El PRD dice | Lo que encontramos | Estado |
|---|---|---|---|
| 30 | "Las mujeres dedican en promedio 7:04 horas diarias al cuidado no remunerado frente a 3:30 de los hombres" | No aparece en ninguna fuente oficial. La más reciente es la ENUT 2024-2025 del DANE ([presentación de junio de 2026](https://www.dane.gov.co/files/operaciones/ENUT/pres-ENUT-2024-2025-2.pdf)): en Bogotá, mujeres 6:58 y hombres 3:41; en Colombia, 7:35 y 3:14. Ojo: es trabajo no remunerado (oficios de la casa más cuidado), no solo cuidado | Sin fuente: cambiar por Bogotá 6:58 frente a 3:41 |
| 31 | "Más de 1,2 millones de cuidadoras no remuneradas en Bogotá" | La cifra existe, pero sin "más de", y se refiere a mujeres que se dedican solo al cuidado no pagado ([bogota.gov.co, 16 de septiembre de 2025](https://bogota.gov.co/mi-ciudad/mujer/bogota-es-pionera-en-garantizar-el-tiempo-como-un-derecho-mujeres); el origen es la Secretaría de la Mujer con datos del DANE de 2020 y 2021) | Corregir: "1,2 millones de mujeres en Bogotá se dedican exclusivamente al cuidado no remunerado" |
| 32 | "Principios" de reconocimiento, reducción y redistribución del cuidado | El [Acuerdo 893 de 2023](https://www.alcaldiabogota.gov.co/sisjur/normas/Norma1.jsp?i=139558) los llama objetivos (artículo 3), no principios. Sus principios son otros 14 (artículo 4) | Corregir: decir "objetivos" |
| 33 | Enrutar a la Línea Púrpura, Casas de Justicia y Manzanas del Cuidado | La [Línea Púrpura](https://sdmujer.gov.co/lineapurpura) existe: la opera la Secretaría Distrital de la Mujer, es gratuita, atiende 24 horas a mujeres mayores de 18 años que viven violencias, y no es línea de emergencias ni de denuncia. Desde abril de 2026 también se llega por la Línea 195, opción 7. Casas de Justicia y Manzanas del Cuidado no las verificamos hoy | Confirmado para la Línea Púrpura |
| 34 | Hay puntos sueltos donde iban las citas | Al pegar el texto se perdieron las referencias. Ninguna cifra del anexo trae fuente | Falta la fuente |
| 35 | Campos nuevos: `servidores.genero`, `servidores.es_cuidador_hogar` y `calificaciones.evidencia_sesgo_genero`, con desglose por género | Son datos personales del servidor. La Ley 1581 (artículo 5) llama sensibles a los datos que pueden generar discriminación, y la identidad de género puede hacerlo: si se pide, tiene que ser opcional, con autorización expresa y diciendo que nadie está obligado a responder. En una entidad pequeña, desglosar por género puede identificar a alguien: solo grupos de 10 o más. Y guardar el texto de un servidor marcado como "sesgado" es evaluarlo, algo que el PRD deja fuera de alcance | Hay que decidir (D18) |

Lo bueno del anexo: tiene de dónde agarrarse en fuentes oficiales. La competencia "Orientación a la ciudadanía" del Manual nombra el enfoque de género, y en 2026 hubo 4 sesiones de Cuidadores sobre género y mujeres, entre ellas "Servicio a la ciudadanía con enfoque de Género" y "Ruta Única de Atención a mujeres víctimas de violencia en la Red CADE".

## Las 6 preguntas abiertas del PRD

1. **¿Hay material público de los módulos?** No hay diapositivas ni guías de las sesiones publicadas. Sí hay: el Manual V3 completo, con 25 protocolos y sus casos prácticos (`datos/empleabilidad/manual_indice.json`); los nombres de los 114 temas de 2026, sacados del Power BI público (`datos/empleabilidad/tematicas_cuidadores_2026.md`); y la página de Cuidadores. Fuente: `INVENTARIO_EMPLEABILIDAD.md`.
2. **¿Qué mide hoy la Alcaldía?** Mide la asistencia por cédula (formulario o QR, base de datos y Power BI). Hace una prueba de conocimiento de 5 preguntas de falso o verdadero, que desde 2026 suma al índice de calidad de la entidad. Mide el índice de calidad de respuestas por entidad (coherencia, claridad, calidez, oportunidad y manejo del sistema), la oportunidad de respuesta, el cliente incógnito y las encuestas de satisfacción por canal. No mide habilidades: el CONPES 42 lo pide desde diciembre de 2027 (indicador 3.2). Fuentes: mentoría del 12 de diciembre y los CSV de `datos/empleabilidad/indicadores/`, cada uno con su enlace.
3. **¿Practican desde computador o desde celular?** Depende del puesto. Según la mentoría, en los puntos de atención hay computadores con Windows y en territorio (unos 200 gestores, cifra aproximada) usan celular Android. El Manual pide no usar el celular mientras se atiende (capítulo II, página 11). Una PWA sirve en los dos; falta confirmar en qué momento del día (pregunta 6 de la lista para la Secretaría).
4. **¿Qué metas de piloto aceptaría la Secretaría?** Ninguna fuente lo dice. Las referencias oficiales para proponer: entidad certificada con el 10 % de su equipo (CONPES 42) o el 6 % (página de Cuidadores), 15 entidades certificadas en 2026 y la meta de 1.600 certificados, que ya va en 1.621 listos. Las cifras de hábito y racha son decisión del equipo.
5. **¿A qué hora cierra la entrega?** No está resuelto. Los organizadores dicen 13:00 en la agenda y en la página de retos; la plataforma de Croma, donde se entrega, cuenta hasta las 9:50 a. m. del domingo. Como la plataforma podría cerrarse a esa hora, lo seguro es entregar antes de las 9:50 a. m. y preguntarle al staff hoy mismo.
6. **¿Quiénes son la tercera y la cuarta persona del equipo?** Solo ustedes lo saben.

## Decisiones nuevas para los cuatro

Siguen la numeración de `aportes_al_prd.md`.

| # | Decisión | Opciones |
|---|---|---|
| D17 | Qué hacer con la sección 2SLS | a) Reescribirla en futuro, en el anexo "Evaluación del piloto". b) Sacarla del PRD de la hackathon. c) Dejarla como está. **Decidida el 12-dic:** a), y además se construye: el pop-up aleatorio y el cálculo corren sobre jugadores sintéticos en la demo |
| D18 | Campos de género y de cuidado | a) No pedirlos. b) Pedirlos opcionales, con autorización y solo en agregados de 10 o más. c) Dejarlos para el piloto |
| D19 | Un solo stack | a) Container Apps en la demo y en producción, con nota sobre Kubernetes. b) Railway en la demo y Azure documentado. c) App Service en producción |

## Fuentes verificadas hoy

| Fuente | Resultado |
|---|---|
| Texto del reto en latamgovtech.com | Dice "un equipo de seis personas que da cerca de 120 sesiones al año" |
| Nota de bogota.gov.co, 12 de noviembre de 2025 | Dice más de 7.000 entrenados y más de 1.000 certificados. No dice cuántas sesiones ni de qué tamaño es el equipo |
| Blog de ATD | No abre: error 403 |
| Anuncio de Claude en Microsoft Foundry, 29 de junio de 2026 | Confirma que está disponible para todos, con facturación de Azure y zona de datos en Estados Unidos |
| Retiro de Azure Cache for Redis | Confirma el bloqueo a clientes nuevos desde el 1 de abril de 2026 y el paso a Managed Redis |
| pgvector en PostgreSQL flexible | Confirma; se agrega a la lista de extensiones permitidas |
| Precios de Remotion | Confirma USD 0,01 por video, mínimo de USD 100 al mes y licencia gratis hasta 3 personas |
| TRM del 10 de diciembre de 2026 | 3.486,37 |
| Johnson y Mislin (2011) | Metaanálisis; el resumen no dice en qué dirección cambia el monto |
| Precios de Claude | Tabla de precios de Anthropic con corte al 3 de noviembre de 2026 |
| Resumen de Azure Container Apps | No menciona Kubernetes; por eso la fila 19 no lo afirma |
| ENUT 2024-2025 del DANE y documento de la Secretaría de la Mujer de julio de 2026 | Bogotá 6:58 frente a 3:41; Colombia 7:35 frente a 3:14. El 7:04 frente a 3:30 no aparece |
| bogota.gov.co, 16 de septiembre de 2025 | 1,2 millones de mujeres dedicadas solo al cuidado |
| Acuerdo 893 de 2023 | Reconocer, redistribuir y reducir son objetivos; los principios son 14 |
| Página de la Línea Púrpura | Existe; la opera la Secretaría de la Mujer |
| latamgovtech.com/hackathon y hack.usecroma.com | 13:00 en la agenda; 9:50 a. m. en la cuenta regresiva de la plataforma |

# Cómo generar muchos casos para los juegos

**Para quién:** para quien va a poner a la IA a construir los juegos y para el equipo de contenido (persona 4, HAC-15).

**En corto:**
1. La documentación ya está convertida en **315 semillas**. Una semilla es el encargo de un caso: juego, canal, perfil del ciudadano, un tema real de Bogotá y las frases exactas del Manual que el caso debe respetar.
2. Un script le pasa cada semilla a Claude y recibe un caso.
3. Otro script revisa los casos. Una persona aprueba los buenos y estos pasan a `contenido/casos/`.

Todo esto es un **borrador**: el equipo decide los formatos, quién aprueba y cuántos casos se hacen (ver la sección 7).

---

## 1. Cómo usamos la documentación para alimentar los cursos y los juegos

### La llave que une todo: la entrada del Manual

Cada protocolo del Manual de Servicio a la Ciudadanía V3 tiene una entrada, por ejemplo `III-2.7`, «Protocolo de atención a personas alteradas». Esa entrada aparece en tres lugares:

- **Curso:** cada tarjeta y cada pregunta del curso `curso-alterado` cita `III-2.7` con su página.
- **Juego:** cada caso del Termómetro o de la conversación sobre una persona alterada también cita `III-2.7`.
- **Prueba:** la prueba de los 90 días saca casos con esa misma entrada.

Como comparten la llave, la app puede:
- después de un curso, practicar con juegos del mismo tema, y
- a los 3 meses, medir si se recuerda lo aprendido, con casos nuevos del mismo tema. Eso alimenta el indicador oficial de recordación.

Por ejemplo, una servidora termina el lunes el curso de personas alteradas. Desde el martes:
1. **Calentamiento:** su sesión diaria empieza con un «¿Qué le faltó?» sobre `III-2.7`.
2. **Reto:** juega un Termómetro con un ciudadano muy alterado.
3. **Tres meses después:** la prueba le trae una conversación nueva del mismo protocolo.

### Qué fuente alimenta qué

**1. Manual de Servicio a la Ciudadanía V3** (`datos/manual_indice.json`)
- **Qué trae:** 70 entradas y 446 citas clasificadas en *qué hacer*, *frase recomendada*, *frase a evitar*, *definición*, *norma* y *paso del ciclo*. También 26 casos prácticos.
- **Cursos:**
  - Cada tarjeta cuenta una cita con palabras propias y da la página.
  - En el examen, la respuesta correcta sale de *qué hacer* o *frase recomendada*, y los distractores salen de *frase a evitar*.
  - El caso del Manual sirve de ejemplo en la lección.
- **Juegos:**
  - Cada semilla trae el protocolo y de 3 a 6 citas.
  - *Frase recomendada* da la opción buena del Termómetro y la respuesta modelo.
  - *Frase a evitar* da la opción mala y lo que «le faltó».
  - Las entradas de lenguaje claro dan las reglas de Tradúcelo claro.
  - El caso del Manual **no se copia**: solo sirve para entender la situación.

**2. Modelo de Seguimiento**: los 5 criterios del índice de calidad, más `motivos_incumplimiento.csv`, con los errores reales de octubre a diciembre de 2025.
- **Cursos:** `curso-respuestas` enseña los criterios.
- **Juegos:** cada «¿Qué le faltó?», Tradúcelo claro y conversación de gestión de peticiones trae un `motivo_real`. El caso pone a prueba justo ese error.

**3. `temas_peticiones_gobierno.csv`**: 33 temas reales, tomados de 75.613 peticiones a la Secretaría de Gobierno.
- **Cursos:** los ejemplos de las tarjetas pueden usar estos temas.
- **Juegos:** cada semilla trae un tema para que el caso suene a Bogotá. Se quitaron los nombres de dependencias, «¿Otro?» y «Traslado a…».

**4. Hojas oficiales del reto**: los tipos de habilidad y los 4 indicadores.
- **Cursos:** cada curso tiene un tipo de habilidad (técnica, socioemocional o estratégica).
- **Juegos:** cada semilla dice su `tipo_habilidad`. Así se ve cuánto se practica de cada tipo.

**5. Sesiones de Cuidadores 2026** (`datos/cuidadores_2026_contenido.json` y `datos/indicadores/sesiones_cuidadores_2026.csv`)
- **Cursos:** cada curso dice qué sesión refuerza (`refuerza_sesiones`).
- **Juegos:** después de una sesión, la app propone el curso que la refuerza y sus juegos.

**6. Guías de primeros auxilios psicológicos** (OMS, FICR)
- **Cursos:** solo en `curso-pap`, con palabras propias y la página citada.
- **Juegos:** **no entran** a las semillas, porque la guía de la OMS tiene todos los derechos reservados. Los casos de crisis emocional citan el Manual (`III-2.5`).

**7. Satisfacción por punto de atención** (CSV)
- **Cursos:** no se usa.
- **Juegos:** no se usa. Va solo al panel.

**Cómo se cruzan la rúbrica de la app y el índice de calidad de la Alcaldía:**

| Rúbrica (`contenido/rubrica.json`) | Criterio del índice |
| --- | --- |
| empatía | calidez |
| claridad | claridad |
| solución | coherencia |
| plazo | oportunidad |
| *(ninguno)* | manejo del sistema: es el uso del aplicativo y no tiene juego (pregunta J5) |

**Cómo se cruzan las habilidades de la app y los tipos de las hojas oficiales:**

| Habilidad de la app | Tipo de habilidad |
| --- | --- |
| empatía y manejo de conflicto | socioemocional |
| lenguaje claro y gestión de peticiones | técnica |
| *(ninguna)* | estratégica: todavía no tiene curso ni juego (D24) |

**Qué indicador oficial alimentan los juegos:**

| Indicador oficial | Cómo lo alimentan los juegos |
| --- | --- |
| Recordación a 3 meses | La prueba de los 90 días usa casos nuevos con la misma entrada del curso. |
| Uso activo mensual | La sesión diaria: calentamiento, reto y bonus. Más casos significan menos repetición y más razones para volver. |
| Cuidadores recurrentes | La Ruta del Cuidador (ver `prd/cursos_y_gamificacion.md`). |
| Satisfacción laboral | Los casos no la miden. Se mide con encuesta antes y después (D25). |

### El flujo completo

```
Manual + indicadores ──► armar_cursos.py ────► cursos_ejemplo.json  (tarjetas, examen, reto)
        │                                            │
        │                                            ▼  qué entrada usa cada curso
        └──────────────► armar_semillas.py ──► semillas_casos.jsonl  (315 encargos)
                                                     │
                                                     ▼
                                generar_casos.py  (Claude, salida estructurada)
                                                     │
                                                     ▼
                                generados.jsonl ──► revisar_casos.py ──► una persona aprueba
                                                                              │
                     conversaciones ─► --exportar ─► contenido/casos/  (PR del equipo de contenido)
                     los otros 3 juegos ─► esperan que el equipo acepte sus formatos (J1)
```

---

## 2. Qué hay en esta carpeta

| Archivo | Para qué sirve |
| --- | --- |
| `GENERAR_CASOS.md` | Este documento. |
| `semillas_casos.jsonl` | Las 315 semillas, una por línea. Ya están hechas. |
| `armar_semillas.py` | Vuelve a armar las semillas si cambian los datos o los cursos. |
| `generar_casos.py` | Le pasa cada semilla a Claude y escribe los casos. Tiene un modo sin llamar al modelo. |
| `revisar_casos.py` | Revisa los casos y exporta a `contenido/casos/` los aprobados. |
| `formatos/*.schema.json` | **Propuesta** de formato para ¿Qué le faltó?, Tradúcelo claro y Termómetro. La conversación usa `contratos/schemas/caso_contenido.schema.json`, que ya existe. |
| `ejemplos/generados_ejemplo.jsonl` | Un caso de cada juego, escrito a mano y revisado. Sirve de muestra de lo que debe salir. |

---

## 3. Las semillas

| Juego (PRD) | Semillas | Qué trae cada una |
| --- | --- | --- |
| Conversación con el ciudadano simulado | 158 | Uno de 32 protocolos (29 de población o situación y 3 de gestión de peticiones), uno de 3 canales, 2 perfiles (fácil y difícil) y citas del protocolo y del canal. 24 son de gestión de peticiones y traen un error real. |
| ¿Qué le faltó? | 60 | Un criterio de la rúbrica que debe faltar (15 de cada uno), un canal, un error real y las citas del Manual sobre ese criterio. |
| Tradúcelo claro | 51 | Una regla de lenguaje claro o incluyente del Manual, un tema real y 40 segundos. |
| Termómetro del ciudadano | 46 | Uno de 14 protocolos donde el ánimo cambia mucho (persona alterada, crisis emocional, congestión y otros), un ánimo inicial y hasta 6 frases recomendadas y a evitar. |

**Qué cubren:**
- **Tipo de habilidad:** 126 semillas son técnicas, 91 socioemocionales y 98 de los dos tipos.
- **Cursos:** 95 semillas refuerzan uno de los 5 cursos de ejemplo. Las otras 220 tocan protocolos que todavía no tienen curso, como personas mayores, migrantes o víctimas. Esto sirve para decidir qué cursos hacer después.

**Protocolos que se dejaron por fuera, y por qué:**
- **Violencia contra la mujer y contra niñas, niños y adolescentes** (`III-2.1`): son temas sensibles. Solo entrarían con la revisión de una profesional.
- **Fallecimiento en el punto** (`III-2.8`) **y enfermedad súbita** (`III-2.9`): son emergencias, no una conversación para practicar.
- **Emergencias internas** (`III-2.3`): es un procedimiento.
- **Sobrecarga del propio servidor** (`III-2.6`): va en el curso «Cuidarme para cuidar», no como ciudadano simulado.

**La dificultad (`dificultad_b`) es una regla nuestra, no un dato medido.** Se calcula así:
- **Ánimo:** tranquilo -1, confundido -0,5, preocupado 0, molesto 0,5, angustiado 1, muy alterado 1,5.
- **Prisa:** baja suma 0, media 0,2 y alta 0,4.
- **Conocimiento del trámite:** bajo suma 0,2, medio 0 y alto resta 0,1.

El motor adaptativo la corregirá con las respuestas reales.

---

## 4. El proceso, paso a paso

Todos los comandos se corren desde la raíz del repositorio. Las rutas `datos/...` son las de `docs/contexto/datos/`.

### Paso 0 (solo si cambian los datos o los cursos): volver a armar las semillas

```
python -I -X utf8 docs/contexto/juegos/armar_semillas.py docs/contexto/datos/manual_indice.json docs/contexto/datos/indicadores/motivos_incumplimiento.csv docs/contexto/datos/indicadores/temas_peticiones_gobierno.csv docs/contexto/juegos/semillas_casos.jsonl docs/contexto/datos/cursos_ejemplo.json
```

### Paso 1: generar casos, primero pocos

**Ruta A, con la API.** Las credenciales salen de `ant auth login` o de `ANTHROPIC_API_KEY`, nunca del repositorio.

```
uv run --with anthropic python -I docs/contexto/juegos/generar_casos.py docs/contexto/juegos/semillas_casos.jsonl generados.jsonl --juego conversacion --limite 10
```

- **Modelo:** usa el `MODEL_PRECISO` del `.env`. Si no está, usa `claude-opus-5-5`. Se cambia con `--modelo`.
- **Salida estructurada:** cada respuesta sale ya en el formato del juego.
- **Respaldo:** si el modelo declina por seguridad, el servidor lo reintenta con otro modelo (`fallbacks: "default"`).
- **Si se corta:** se corre otra vez igual y salta lo que ya hizo.
- **Al final:** dice cuántos tokens gastó.

**Ruta B, sin API.** Sirve para generar desde Claude Code o un chat.

```
python -I docs/contexto/juegos/generar_casos.py docs/contexto/juegos/semillas_casos.jsonl prompts.txt --juego termometro --limite 10 --solo-prompts
```

1. Ese comando escribe las instrucciones fijas, el formato y el mensaje de cada semilla, sin llamar al modelo.
2. Se le pasan a la IA de a 5 o 10 semillas.
3. Cada caso se guarda como una línea en `generados.jsonl`, con la misma forma de `ejemplos/generados_ejemplo.jsonl`.

### Paso 2: revisión automática

```
uv run --with jsonschema python -I docs/contexto/juegos/revisar_casos.py generados.jsonl docs/contexto/datos/manual_indice.json docs/contexto/juegos/formatos contratos/schemas/caso_contenido.schema.json
```

Revisa:
- el formato de cada juego;
- que cada cita esté **tal cual** en el Manual;
- que no se cuelen correos, números largos, cédulas ni direcciones;
- los largos: 70 palabras en las respuestas, 45 en Tradúcelo claro y 40 por turno en el Termómetro;
- el trato de «usted»;
- que el árbol del Termómetro no tenga caminos rotos;
- que no haya ids repetidos ni casos repetidos.

Lo que sale con ✗ se corrige o se bota. Lo que sale con ! es un aviso para la persona que revisa.

### Paso 3: revisión humana

La persona que aprueba revisa cada caso con esta lista y le pone `"aprobado": true` si cumple:

- [ ] Suena a una atención real en Bogotá.
- [ ] Respeta a la población y usa los términos que recomienda el Manual.
- [ ] La respuesta modelo saca 1 en los cuatro criterios de la rúbrica.
- [ ] Nada parece un trámite, requisito o plazo oficial de una entidad real.
- [ ] Las citas tienen que ver con lo que pasa en el caso.

### Paso 4: llevar las conversaciones aprobadas a la app

```
uv run --with jsonschema python -I docs/contexto/juegos/revisar_casos.py generados.jsonl docs/contexto/datos/manual_indice.json docs/contexto/juegos/formatos contratos/schemas/caso_contenido.schema.json --exportar contenido/casos
uv run -q --with jsonschema python -I .github/scripts/validar_contratos.py
```

- **Qué exporta:** solo las conversaciones aprobadas y sin errores.
- **`orden`:** sigue al último que ya existe y va de la más fácil a la más difícil.
- **Qué no toca:** no pisa ningún archivo que ya exista.
- **Cómo entra:** en una rama del equipo de contenido (HAC-15) y con un PR, porque `contenido/` es de ellos.

### Paso 5: los otros tres juegos

Sus formatos son una **propuesta**. Si el equipo los acepta, pasan a `contratos/schemas/`, a cargo de quien maneja `contratos/`, y los casos aprobados se cargan donde el equipo decida (J1). Mientras tanto, los ítems aprobados se guardan en `generados.jsonl`.

---

## 5. Costo y tiempo (estimado, sin medir)

- **Por semilla:** unos 3.000 tokens de entrada y de 1.500 a 3.000 de salida.
- **Con Sonnet 5.5** (2 dólares por millón de entrada y 10 por millón de salida): las 315 semillas costarían **entre 5 y 12 dólares**.
- **Con Opus 5.5:** más o menos el doble.
- **Tiempo:** con 4 llamadas en paralelo, entre media hora y una hora.

Son cuentas a ojo. Lo correcto es correr `--limite 10`, leer los tokens que muestra el script al final y multiplicar.

---

## 6. Reglas que no se negocian

1. **Todo caso es ficticio** y queda marcado así (`"ficticio": true`). No lleva nombres completos, cédulas, teléfonos, correos, direcciones ni radicados.
2. **Nada se presenta como trámite, requisito o plazo oficial** de una entidad real.
3. **Cada caso cita el Manual con la frase exacta y la página.** Sin cita no entra.
4. **El texto de la guía de la OMS no entra a ningún caso.**
5. **Los protocolos sensibles quedan por fuera** hasta que el equipo decida otra cosa (J7).
6. **`contenido/` es del equipo de contenido.** Los casos entran por su PR, no directo.
7. **Los puntajes de los juegos no sirven para evaluar el desempeño de nadie.** Nunca se muestran grupos de menos de 10 personas.

---

## 7. Preguntas abiertas para el equipo

| # | Pregunta | Mientras tanto |
| --- | --- | --- |
| J1 | ¿Aceptamos los formatos propuestos de ¿Qué le faltó?, Tradúcelo claro y Termómetro? ¿Van a `contratos/`? | Viven en `docs/contexto/juegos/formatos/`. |
| J2 | ¿Quién aprueba los casos? (D22) | La persona 4 de contenido, y se marcan como borrador hasta que un formador los vea. |
| J3 | ¿Qué modelo usamos para generar? | `MODEL_PRECISO`. |
| J4 | ¿Cuántos casos necesita la demo? | 10 por juego, de varios protocolos y canales. |
| J5 | Manejo del sistema, el quinto criterio del índice, no tiene juego. ¿Lo dejamos fuera? | Fuera. Solo aparece como error real en gestión de peticiones. |
| J6 | Las habilidades estratégicas no tienen juego. (D24) | Sin juego. |
| J7 | ¿Dejamos fuera del MVP los protocolos sensibles (violencia, fallecimiento, emergencias)? | Fuera. |
| J8 | ¿Repartimos los temas según cuántas peticiones tienen? Hoy van en rueda: «Información de trámites», el más común, sale tanto como uno raro. | En rueda. |
| J9 | En el Termómetro, la opción tibia lleva al camino «peor». ¿Nos sirve así? | Así. |
| J10 | `dificultad_b` es una regla nuestra. ¿La ajustamos después de la demo con datos reales? | La regla de la sección 3. |

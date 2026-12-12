# Indicadores reales de la Alcaldía

Cifras que la Secretaría General ya publica sobre la atención de cada entidad. Armado el 12 de diciembre de 2026, antes de la 1:00 p.m., como investigación. Ningún archivo trae números de petición, dependencias ni nombres de personas: solo cuentas por entidad.

El nombre de cada entidad está escrito igual en todos los archivos, para poder unirlos.

## Archivos

| Archivo | Qué trae | Filas |
|---|---|---|
| `indice_calidad_respuestas.csv` | Índice de calidad de las respuestas a peticiones en Bogotá te escucha, por entidad, para las respuestas de octubre, noviembre y diciembre de 2025. Muestra, respuestas con incumplimiento, índice y cuántas no cumplieron cada uno de los cinco criterios | 184 |
| `motivos_incumplimiento.csv` | Por qué no cumplió cada respuesta, con las palabras del evaluador de la Alcaldía, contado por entidad, mes y criterio | 492 |
| `oportunidad_2026.csv` | Porcentaje de peticiones respondidas dentro del término legal, por entidad, septiembre y octubre de 2026 | 124 |
| `cliente_incognito_2025.csv` | Índice de calidad del servicio (cliente incógnito) de 2025 y 2024: Distrito, canal y sector | 35 |
| `sesiones_cuidadores_2026.csv` | Sesiones de Cuidadores de la Confianza del 4 de marzo al 27 de noviembre de 2026, una fila por día: registros de asistencia, primera y última temática, bloque y habilidad. Sale del Power BI público ("Mostrar como tabla"). Explicación en `../tematicas_cuidadores_2026.md` | 90 |
| `satisfaccion_2026_por_pregunta.csv` | Encuestas de satisfacción del 1 de septiembre al 11 de diciembre de 2026: por canal (presencial, telefónico, virtual) y por pregunta, cuántos 1, 2, 3, 4 y 5, el % de 5, el % de 4, el % de 1 a 3 y el % de 4 y 5 | 27 |
| `satisfaccion_2026_presencial_por_punto.csv` | Canal presencial, por punto de atención: encuestas, % de 5 en cada pregunta, promedio, pregunta más baja, % resuelto, motivo principal de no resolución, trámite más encuestado y localidad de residencia más frecuente | 75 |
| `temas_peticiones_gobierno.csv` | Los 50 temas más comunes de 75.613 peticiones a la Secretaría de Gobierno, de 2022 a 2026, que cubren el 98 % del total: cuántas hay, su porcentaje, el tipo de petición y el canal más comunes, y los años. Sale del archivo de datos abiertos. Algunos "temas" son nombres de dependencias o "¿Otro?": no usarlos como caso | 50 |

### Cómo leer las encuestas de satisfacción

- Salen de `datos/insumos/ENCUESTAS ... ANONIMIZADO.xlsx`, que pasaron los mentores. Aquí solo hay conteos; no se copió texto libre ni filas.
- No traen quién atendió. Se puede cortar por punto, entidad, trámite, fecha y localidad de residencia, pero no por funcionario.
- No todas las preguntas dependen del servidor. Del servidor: trato, claridad, pertinencia y tiempo invertido. De la operación o el lugar: espera, acceso físico, espacio, calidad de la llamada o la conexión y menú de opciones.
- Un punto con pocas encuestas no dice mucho: 18 puntos tienen 100 o más; el resto, menos.
- El "% de 5" es nuestra forma de leerlo (solo el 5 cuenta como bueno, como en Asurion). La Alcaldía reporta satisfacción con otro cálculo.

## Cómo se calcula el índice de calidad

Es la fórmula del Modelo de Seguimiento, Acompañamiento y Evaluación: 100 % menos las respuestas con al menos un incumplimiento, dividido por la muestra. Una respuesta se revisa contra cinco criterios: coherencia, claridad, calidez, oportunidad y manejo del sistema.

- La fila `TODAS LAS ENTIDADES` es la cifra que la Alcaldía publica en la hoja resumen del archivo.
- Las filas por entidad las calculamos con esa fórmula sobre la base que viene en el mismo archivo. Los totales dan igual a los publicados en los tres meses.
- `periodo` es el mes de las respuestas. La Alcaldía las evalúa y publica el mes siguiente (`mes_evaluacion`).

## Cuidados al mostrarlo

1. **La muestra es pequeña:** entre 12 y 35 respuestas por entidad al mes. Una sola respuesta mala mueve el índice de una entidad entre 3 y 8 puntos. Mostrar siempre la muestra al lado del porcentaje.
2. **No hay índice de calidad de 2026.** Al 12 de diciembre de 2026 lo último publicado son las respuestas de diciembre de 2025. De 2026 solo hay oportunidad, que es otro indicador: mide todas las peticiones, no una muestra, y solo mira el plazo.
3. **Hay tres metas distintas.** El archivo dice "meta política pública 0,88", el tablero público de la Alcaldía marca 84 % y las cartas a las entidades piden 100 %. Decir cuál se muestra.
4. **Octubre de 2025 de la Secretaría de Gobierno puede cambiar.** Una carta de diciembre de 2025 anuncia una corrección de esa evaluación.
5. **El cliente incógnito por entidad no está aquí.** El informe solo lo trae por sector. El detalle por entidad está en el tablero público de la Alcaldía; no lo copiamos porque no lo pudimos comprobar dos veces.

## Fuentes

- Archivos mensuales "Reporte gestión de peticiones" y cartas por entidad: https://secretariageneral.gov.co/transparencia-y-acceso-la-informacion-publica/informes-sobre-la-calidad
- Informe mensual "Gestión de peticiones entidades distritales": https://secretariageneral.gov.co/transparencia-y-acceso-la-informacion-publica/informes-sobre-acceso-informacion-quejas-y-reclamos-0
- Informe del índice de calidad del servicio (cliente incógnito): https://secretariageneral.gov.co/transparencia-y-acceso-la-informacion-publica/informe-del-indice-de-calidad-del-servicio
- La columna `url` de cada fila lleva al archivo exacto de donde salió la cifra.

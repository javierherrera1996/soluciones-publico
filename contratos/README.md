# Contratos

Fuente de verdad entre back, front y contenido (HAC-2). Si un formato cambia, cambia aquí primero y en el mismo PR que lo usa.

- `schemas/<nombre>.schema.json`: JSON Schema 2020-12. Se citan entre sí con `"$ref": "<nombre>.schema.json"`.
- `ejemplos/<nombre>.json` o `<nombre>.<variante>.json`: datos ficticios que cumplen su schema. El front los usa como servidor falso (MSW) y las pruebas de la API como referencia.
- Validar: `pip install jsonschema && python .github/scripts/validar_contratos.py` (la CI lo corre en cada PR).

## Rutas

`Rol`: quién puede llamarla (SPEC §14). «Admin no demo»: la cuenta demo de admin recibe `SIN_PERMISO`.

### Sprint 1

| Método | Ruta | Rol | Entrada | Salida |
| --- | --- | --- | --- | --- |
| GET | `/salud` | — | — | `salud` |
| POST | `/v1/demo/sesion` | — | `demo_entrada` | `demo_sesion`; sin configurar o con Supabase caído, `NO_DISPONIBLE` |
| GET | `/v1/yo` | los dos | — | `yo` (`juego` es `null` para un admin) |
| GET | `/v1/casos/siguiente` | usuario | — | `caso` |
| POST | `/v1/respuestas` | usuario | `nueva_respuesta` | `respuesta_creada` |
| POST | `/v1/respuestas/{respuesta_id}/autoevaluacion` | usuario | `autoevaluacion` | `estado_juego` |
| GET | `/v1/juego` | usuario | — | `estado_juego` |
| GET | `/v1/admin/usuarios?rol=&q=` | admin | — | `lista_usuarios` |
| PATCH | `/v1/admin/usuarios/{id}` | admin no demo (no el propio) | `cambio_rol` | `perfil` |

### Sprint 3: banco de preguntas, motor y notificaciones

| Método | Ruta | Rol | Entrada | Salida |
| --- | --- | --- | --- | --- |
| GET | `/v1/preguntas/siguiente` | usuario | `?habilidad=` (opcional) | `pregunta` (sin la correcta); `NO_ENCONTRADO` si no hay aprobadas |
| POST | `/v1/preguntas/{id}/respuesta` | usuario | `respuesta_pregunta` | `resultado_pregunta` |
| GET | `/v1/dominio` | usuario | — | `dominio` |
| GET | `/v1/yo/dominio` | usuario | — | `dominio_dimensiones` |
| GET | `/v1/sesion/hoy` | usuario | — | `sesion_hoy` |
| GET | `/v1/admin/preguntas?estado=&origen=&q=` | admin | — | `lista_preguntas_admin` |
| POST | `/v1/admin/preguntas` | admin no demo | `nueva_pregunta` (la habilidad es obligatoria; el grupo sale de ella) | `pregunta_admin` (201) |
| PATCH | `/v1/admin/preguntas/{id}` | admin no demo | `cambio_pregunta` | `pregunta_admin`; aprobar sin la cita verificada da `VALIDACION` |
| GET | `/v1/admin/documentos` | admin | — | `lista_documentos` |
| POST | `/v1/admin/documentos` | admin no demo | `nuevo_documento` | `documento` (201) |
| POST | `/v1/admin/documentos/{id}/generar` | admin no demo | — | `documento`; sin `ANTHROPIC_API_KEY`, `NO_DISPONIBLE` |
| GET | `/v1/notificaciones` | los dos | — | `lista_notificaciones` |
| POST | `/v1/notificaciones/{id}/leida` | los dos | — | `notificacion` |
| GET | `/v1/notificaciones/preferencias` | los dos | — | `preferencias_notificacion` |
| PUT | `/v1/notificaciones/preferencias` | los dos | `preferencias_notificacion` | `preferencias_notificacion` |
| GET | `/v1/notificaciones/clave` | los dos | — | `clave_push`; sin llaves VAPID, `NO_DISPONIBLE` |
| POST | `/v1/notificaciones/suscripcion` | los dos | `suscripcion_push` | 204 sin cuerpo |
| DELETE | `/v1/notificaciones/suscripcion` | los dos | `suscripcion_push` | 204 sin cuerpo |
| POST | `/v1/interno/notificaciones/despachar` | cron (`X-Cron-Secreto`) | — | conteo (sin contrato: solo lo lee el cron) |
| GET | `/v1/admin/impacto` | admin (también demo) | — | `impacto_panel` |
| GET | `/v1/admin/impacto/csv` | admin (también demo) | — | CSV de los agregados (sin contrato) |

Toda ruta, salvo `/salud`, `/v1/demo/sesion` y `/v1/interno/*`, exige `Authorization: Bearer <token de Supabase>`. Las de `/v1/interno/*` exigen `X-Cron-Secreto` igual a `CRON_SECRETO`. Los errores siguen `error` (SPEC §5.2).

Los casos del contenido se escriben con `caso_contenido` (incluye `respuesta_modelo` y `orden`); la API nunca entrega `respuesta_modelo` antes de que la persona responda. Del mismo modo, `pregunta` no trae la correcta, la explicación ni las fuentes: llegan en `resultado_pregunta`, después de responder.

## Preguntas y fuentes

- `pregunta_admin` es `pregunta` más la respuesta, las fuentes y la revisión. Una pregunta aprobada siempre tiene `cita_verificada: true`; la calcula la API (SPEC §7).
- `opcion_multiple` lleva 4 opciones (5 como máximo) y `verdadero_falso`, «Verdadero» y «Falso». `correcta` es un índice desde 0 y siempre cae dentro de las opciones; los schemas lo revisan con `if`/`then`.
- Cada `fuente` trae `tipo` (`manual`, `documento` u `otra`) y `referencia`. En `manual` y `documento` el `texto` (cita exacta) es obligatorio, y `documento` lleva `documento_id`.
- Las preguntas de `docs/contexto/datos/cursos_ejemplo.json` caben sin perder datos: las fuentes que no son del Manual pasan como `otra`, con su tipo original y sus campos sueltos en `detalle` (SPEC §6).
- Los schemas que citan otro (`lista_preguntas_admin`, `pregunta_admin`, `resultado_pregunta`, …) necesitan un `referencing.Registry` con todos los schemas, como en `.github/scripts/validar_contratos.py` y `api/tests/test_contratos_sprint3.py`.

## Juegos de confianza (HAC-28 a HAC-32)

| Método | Ruta | Rol | Entrada | Salida |
| --- | --- | --- | --- | --- |
| GET | `/v1/confianza/estado` | usuario | — | `confianza_estado` |
| POST | `/v1/confianza/consentimiento` | usuario | `confianza_consentimiento` | `confianza_estado`; otra versión, `VALIDACION` |
| POST | `/v1/confianza/decisiones` | usuario | `confianza_decision` | `confianza_decision_guardada`; sin consentimiento, `SIN_PERMISO` |
| GET | `/v1/confianza/resultados` | usuario | — | `confianza_resultados` |
| GET | `/v1/confianza/popup` | usuario | — | `confianza_popup` |
| POST | `/v1/confianza/popup/visto` | usuario | — | 204 sin cuerpo |
| POST | `/v1/confianza/popup/respuesta` | usuario | `confianza_popup_respuesta` | 204 sin cuerpo |
| POST | `/v1/practica/inicio` | usuario | `confianza_inicio_practica` | 204 sin cuerpo |
| POST | `/v1/interno/confianza/emparejar` | cron (`X-Cron-Secreto`) | — | conteo (sin contrato) |

- `confianza_decision` cambia de forma según `juego` (`if`/`then`); `confianza_resultado` trae el `detalle` de los dos papeles. Los ejemplos con variante (`confianza_decision.dictador.json`, …) muestran cada juego.
- Con `CONFIANZA_ACTIVA=false` las cuatro primeras rutas responden `NO_DISPONIBLE`. Reglas, rondas, emparejamiento y eventos del pop-up: SPEC §7.1.

## Juegos con IA (agente S: HAC-47, 48, 50 y 52)

Solo rol usuario. Sin `ANTHROPIC_API_KEY` o con el gasto del día agotado (`IA_LIMITE_DIARIO_USD`), `NO_DISPONIBLE`; con el tope diario de la persona, `LIMITE`.

| Método | Ruta | Entrada | Salida |
| --- | --- | --- | --- |
| POST | `/v1/conversaciones?habilidad=&momento=` | — | `conversacion_inicio` (201); el primer mensaje es el enunciado del caso |
| POST | `/v1/conversaciones/{id}/turnos` | `conversacion_nuevo_turno` | `conversacion_respuesta`; después de 6 turnos, `SESION_CERRADA` |
| POST | `/v1/conversaciones/{id}/calificar` | — | `conversacion_resultado`; si ya estaba calificada, la misma calificación |
| GET | `/v1/traducelo/siguiente?habilidad=&momento=` | — | `traducelo_frase` (sin la versión clara) |
| POST | `/v1/traducelo/{frase_id}/respuesta` | `traducelo_respuesta` | `traducelo_resultado` |

`conversacion_criterio` es un criterio calificado: la mediana de tres lecturas, `incierto` si se separan más de 0,3, y la cita del Manual. `traducelo_contenido` es el formato de `contenido/juegos/traducelo_claro.json`. `caso_contenido` suma `fuentes` (opcional).

## Hábito, liga, encuesta y panel de aprendizaje (HAC-39, 41, 43, 44)

| Ruta | Rol | Entrada | Salida |
| --- | --- | --- | --- |
| `GET /v1/gamificacion` | usuario | | `gamificacion_estado` |
| `GET /v1/liga` | usuario | | `liga_semanal` |
| `PATCH /v1/liga/preferencia` | usuario | `liga_preferencia` | `liga_preferencia` |
| `POST /v1/pausa` | usuario | `gamificacion_pausa` | `gamificacion_estado` |
| `GET /v1/gamificacion/encuesta` | usuario | | `gamificacion_encuesta` |
| `POST /v1/gamificacion/encuesta` | usuario | `gamificacion_encuesta_respuesta` | `gamificacion_encuesta` |
| `GET /v1/panel/aprendizaje?sinteticos=incluir\|excluir` | admin | | `aprendizaje_panel` |
| `GET /v1/panel/aprendizaje.csv` | admin | | CSV `seccion,grupo,indicador,valor` |

`contenido/simulacion/resultado.json` sigue `aprendizaje_simulacion` (lo escribe `api/scripts/simular_aprendices.py`).

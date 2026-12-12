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
| GET | `/v1/preguntas/siguiente` | usuario | — | `pregunta` (sin la correcta); `NO_ENCONTRADO` si no hay aprobadas |
| POST | `/v1/preguntas/{id}/respuesta` | usuario | `respuesta_pregunta` | `resultado_pregunta` |
| GET | `/v1/dominio` | usuario | — | `dominio` |
| GET | `/v1/admin/preguntas?estado=&origen=&q=` | admin | — | `lista_preguntas_admin` |
| POST | `/v1/admin/preguntas` | admin no demo | `nueva_pregunta` | `pregunta_admin` (201) |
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

Toda ruta, salvo `/salud`, `/v1/demo/sesion` y `/v1/interno/*`, exige `Authorization: Bearer <token de Supabase>`. Las de `/v1/interno/*` exigen `X-Cron-Secreto` igual a `CRON_SECRETO`. Los errores siguen `error` (SPEC §5.2).

Los casos del contenido se escriben con `caso_contenido` (incluye `respuesta_modelo` y `orden`); la API nunca entrega `respuesta_modelo` antes de que la persona responda. Del mismo modo, `pregunta` no trae la correcta, la explicación ni las fuentes: llegan en `resultado_pregunta`, después de responder.

## Preguntas y fuentes

- `pregunta_admin` es `pregunta` más la respuesta, las fuentes y la revisión. Una pregunta aprobada siempre tiene `cita_verificada: true`; la calcula la API (SPEC §7).
- `opcion_multiple` lleva 4 opciones (5 como máximo) y `verdadero_falso`, «Verdadero» y «Falso». `correcta` es un índice desde 0 y siempre cae dentro de las opciones; los schemas lo revisan con `if`/`then`.
- Cada `fuente` trae `tipo` (`manual`, `documento` u `otra`) y `referencia`. En `manual` y `documento` el `texto` (cita exacta) es obligatorio, y `documento` lleva `documento_id`.
- Las preguntas de `docs/contexto/datos/cursos_ejemplo.json` caben sin perder datos: las fuentes que no son del Manual pasan como `otra`, con su tipo original y sus campos sueltos en `detalle` (SPEC §6).
- Los schemas que citan otro (`lista_preguntas_admin`, `pregunta_admin`, `resultado_pregunta`, …) necesitan un `referencing.Registry` con todos los schemas, como en `.github/scripts/validar_contratos.py` y `api/tests/test_contratos_sprint3.py`.

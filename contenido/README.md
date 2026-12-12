# Contenido

Casos, rúbrica y textos de los juegos en JSON. Lo edita el equipo de contenido sin tocar el código (dueño: contenido, HAC-15).

- `casos/<id>.json`: un archivo por caso, válido contra `contratos/schemas/caso_contenido.schema.json`. El nombre del archivo es el `id` del caso (`caso-...`).
- `rubrica.json`: los cuatro criterios (empatía, claridad, solución y plazo) con anclas de 0, 0,5 y 1, válida contra `contratos/schemas/rubrica.schema.json`.

## Cómo escribir un caso

- `enunciado`: lo que dice el ciudadano, en primera persona, natural y corto (1 a 3 frases).
- `canal`: `ventanilla`, `telefono` o `digital`. `habilidades`: una o dos de `empatia`, `lenguaje_claro`, `manejo_conflicto` y `gestion_peticiones`.
- `perfil`: `animo` (cómo llega la persona), `prisa` y `conocimiento_tramite` (`baja`/`bajo`, `media`/`medio` o `alta`/`alto`).
- `dificultad_b`: dificultad inicial del motor (Elo), de -1 (fácil) a 1 (difícil); el motor la ajusta con el uso.
- `orden`: posición en el orden fijo del sprint 1, de la más fácil a la más difícil. No se repite entre casos.
- `respuesta_modelo`: la que sacaría 1 en los cuatro criterios de la rúbrica, en unas 70 palabras como máximo. Reconoce la emoción antes de explicar, usa frases cortas sin tecnicismos, da un paso concreto y verificable, y dice cuándo y por qué medio tendrá respuesta. Trato de «usted».

Todo es ficticio: ningún dato real de ciudadanos ni de servidores (nombres, números de documento, direcciones o teléfonos). Se pueden nombrar trámites genéricos (certificado, factura, cita, radicado) sin presentar procedimientos o plazos de una entidad real como si fueran oficiales.

## Validar

```bash
uv run -q --with jsonschema python -I .github/scripts/validar_contratos.py
```

El validador (también en la CI) revisa cada caso contra `caso_contenido`, que su `id` coincida con el nombre del archivo y que ningún `orden` se repita; y la rúbrica contra `rubrica`, sin criterios repetidos.

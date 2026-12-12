// Tipos del flujo de práctica, escritos a mano e iguales a contratos/schemas/. Si un schema cambia, cambia aquí.

export type Canal = "ventanilla" | "telefono" | "digital";

export type Habilidad = "empatia" | "lenguaje_claro" | "manejo_conflicto" | "gestion_peticiones";

/** caso.schema.json: GET /v1/casos/siguiente (sin respuesta modelo). */
export type Caso = {
  id: string;
  titulo: string;
  habilidades: Habilidad[];
  enunciado: string;
  canal: Canal;
  perfil?: {
    animo: string;
    prisa?: "baja" | "media" | "alta";
    conocimiento_tramite?: "bajo" | "medio" | "alto";
    [otro: string]: unknown;
  };
  dificultad_b: number;
};

export type IdCriterio = "empatia" | "claridad" | "solucion" | "plazo";

/** Puntaje de un criterio en la autoevaluación: No, A medias o Sí. */
export type Puntaje = 0 | 0.5 | 1;

export type ClaveAncla = "0" | "0.5" | "1";

/** rubrica.schema.json: cuatro criterios con anclas de 0, 0,5 y 1. */
export type Rubrica = {
  criterios: Array<{ id: IdCriterio; nombre: string; anclas: Record<ClaveAncla, string> }>;
};

export type Criterio = Rubrica["criterios"][number];

/** nueva_respuesta.schema.json: POST /v1/respuestas. */
export type NuevaRespuesta = { caso_id: string; texto: string };

/** respuesta_creada.schema.json: salida de POST /v1/respuestas. */
export type RespuestaCreada = { respuesta_id: string; respuesta_modelo: string; rubrica: Rubrica };

/** autoevaluacion.schema.json: POST /v1/respuestas/{id}/autoevaluacion. */
export type Autoevaluacion = Record<IdCriterio, Puntaje>;

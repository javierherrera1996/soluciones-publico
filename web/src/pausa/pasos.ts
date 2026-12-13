// Tiempos de la pausa activa: respiración 4-4-4 durante un minuto y un estiramiento de 20 segundos.

export const SEGUNDOS_RESPIRACION = 60;
export const SEGUNDOS_ESTIRAMIENTO = 20;
const TIEMPO_FASE = 4;

export type Fase = "inhala" | "sosten" | "exhala";

export const TEXTO_FASE: Record<Fase, string> = { inhala: "Inhala", sosten: "Sostén", exhala: "Exhala" };

/** Fase y cuenta regresiva (4, 3, 2, 1) en el segundo `t` (0 a 59) de la respiración. */
export function faseRespiracion(t: number): { fase: Fase; cuenta: number } {
  const ciclo = ((t % (3 * TIEMPO_FASE)) + 3 * TIEMPO_FASE) % (3 * TIEMPO_FASE);
  const fase: Fase = ciclo < TIEMPO_FASE ? "inhala" : ciclo < 2 * TIEMPO_FASE ? "sosten" : "exhala";
  return { fase, cuenta: TIEMPO_FASE - (ciclo % TIEMPO_FASE) };
}

/** Lo que dura la pausa para la API: entre 10 y 600 segundos (contrato gamificacion_pausa). */
export function segundosParaApi(ms: number): number {
  return Math.min(600, Math.max(10, Math.round(ms / 1000)));
}

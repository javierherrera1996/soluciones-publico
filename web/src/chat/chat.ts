// Lógica del chat de escenarios, sin React: qué se envía a POST /v1/chat y los ejemplos para empezar.
import type { MensajeChat, MensajeEnPantalla } from "./tipos";

export const MAX_MENSAJES = 10;
export const MAX_TEXTO = 1000;

export const AVISO = "La IA puede equivocarse. Revisa el Manual. No escribas datos personales.";

/** Tres ejemplos para empezar: uno por dimensión (técnica, socioemocional y estratégica). */
export const EJEMPLOS: readonly { dimension: string; color: "azul" | "morado" | "naranja"; texto: string }[] = [
  { dimension: "Técnico", color: "azul", texto: "¿Qué hago si llega una persona sorda y no hay intérprete?" },
  {
    dimension: "Socioemocional",
    color: "morado",
    texto: "Un ciudadano llega gritando porque lleva dos horas en la fila. ¿Cómo lo calmo?",
  },
  {
    dimension: "Estratégico",
    color: "naranja",
    texto: "Lo que pide no es competencia de mi entidad. ¿Cómo lo oriento para que no pierda el viaje?",
  },
];

/**
 * Lo que se envía a la API: los últimos 10 mensajes (el último es la pregunta nueva), cada uno con 1.000
 * caracteres como mucho. Las respuestas largas de la IA se recortan: solo sirven de contexto.
 */
export function historialParaEnviar(mensajes: readonly MensajeEnPantalla[]): MensajeChat[] {
  return mensajes.slice(-MAX_MENSAJES).map(({ rol, texto }) => ({ rol, texto: texto.slice(0, MAX_TEXTO) }));
}

/** «Manual, capítulo III, página 31»: la página impresa se reinicia en cada capítulo. */
export function referenciaCita(capitulo: string, pagina: number): string {
  return `Manual de Servicio a la Ciudadanía, capítulo ${capitulo}, página ${pagina}`;
}

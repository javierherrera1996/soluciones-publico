// Textos del flujo de práctica (español de Colombia, tono de juego).
import type { Liga } from "../lib/tipos";
import type { ClaveAncla, IdCriterio, Puntaje } from "./tipos";

const CANALES: Record<string, { nombre: string; frase: string }> = {
  ventanilla: { nombre: "Ventanilla", frase: "en ventanilla" },
  telefono: { nombre: "Teléfono", frase: "por teléfono" },
  digital: { nombre: "Digital", frase: "por canal digital" },
};

/** «Ventanilla», «Teléfono» o «Digital». Si la API manda otro canal, se muestra tal cual. */
export function nombreCanal(canal: string): string {
  return CANALES[canal]?.nombre ?? canal;
}

/** «en ventanilla», «por teléfono» o «por canal digital». */
export function fraseCanal(canal: string): string {
  return CANALES[canal]?.frase ?? canal;
}

/** Las diez habilidades de la tabla `habilidades` (migración 0007), con el nombre que guarda la API. */
const HABILIDADES: Record<string, string> = {
  protocolos_atencion: "Protocolos de atención",
  atencion_diferencial: "Atención diferencial",
  gestion_peticiones: "Gestión de peticiones",
  lenguaje_claro: "Lenguaje claro",
  empatia: "Empatía",
  manejo_conflicto: "Manejo de conflicto",
  autocuidado: "Autocuidado",
  orientacion_ciudadania: "Orientación a la ciudadanía",
  trabajo_equipo: "Trabajo en equipo",
  adaptacion_aprendizaje: "Adaptación y aprendizaje",
};

export function nombreHabilidad(habilidad: string): string {
  return HABILIDADES[habilidad] ?? habilidad;
}

export const PRISA: Record<string, string> = { baja: "Baja", media: "Media", alta: "Alta" };

export const CONOCIMIENTO: Record<string, string> = { bajo: "Poco", medio: "Algo", alto: "Bastante" };

const LIGAS: Record<Liga, string> = { bronce: "Bronce", plata: "Plata", oro: "Oro", diamante: "Diamante" };

export function nombreLiga(liga: string): string {
  return LIGAS[liga as Liga] ?? liga;
}

/** Opciones de la autoevaluación (SPEC §7 y pantalla 03a), en el orden del boceto: No, A medias, Sí. */
export const OPCIONES: ReadonlyArray<{ valor: Puntaje; clave: ClaveAncla; nombre: string; cifra: string; tono: "rojo" | "naranja" | "verde" }> = [
  { valor: 0, clave: "0", nombre: "No", cifra: "0", tono: "rojo" },
  { valor: 0.5, clave: "0.5", nombre: "A medias", cifra: "0,5", tono: "naranja" },
  { valor: 1, clave: "1", nombre: "Sí", cifra: "1", tono: "verde" },
];

/** «Lo que se evalúa» en la pantalla 02. Los ids son los de rubrica.schema.json; las anclas llegan después de responder. */
export const LO_QUE_SE_EVALUA: ReadonlyArray<{ id: IdCriterio; nombre: string; pista: string }> = [
  { id: "empatia", nombre: "Empatía", pista: "Reconoce cómo se siente la persona antes de explicar." },
  { id: "claridad", nombre: "Claridad", pista: "Frases cortas, sin tecnicismos." },
  { id: "solucion", nombre: "Solución", pista: "Un paso concreto que la persona puede comprobar." },
  { id: "plazo", nombre: "Plazo", pista: "Cuándo y por qué medio tendrá respuesta." },
];

/** «días seguidos practicando», o una invitación si la racha está en cero. */
export function textoRacha(racha: number): string {
  if (racha === 0) return "Practica hoy y enciende tu racha.";
  return racha === 1 ? "día seguido practicando" : "días seguidos practicando";
}

export function dias(n: number): string {
  return n === 1 ? "1 día" : `${formatoNumero(n)} días`;
}

// «min2»: separador de miles desde las 5 cifras (2000, 18.400), como en la norma del español; igual en todos los navegadores.
// (El tipo de useGrouping en la lib ES2022 de TypeScript solo admite boolean; los navegadores sin «min2» lo toman como true.)
const FORMATO_NUMERO = new Intl.NumberFormat("es-CO", { useGrouping: "min2" } as unknown as Intl.NumberFormatOptions);

export function formatoNumero(n: number): string {
  return FORMATO_NUMERO.format(n);
}

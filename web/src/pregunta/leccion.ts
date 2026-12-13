// Lógica pura de una lección de Pregunta del Manual (HAC-46): cola con las falladas al final, racha de aciertos y
// estilo de cada pregunta. Sin React, para probarla sola (leccion.test.ts).
import type { Momento, Pregunta, ResultadoPregunta } from "../juegos/tipos";

// Tamaño de la lección -------------------------------------------------------------------------

/** 3 preguntas nuevas en el calentamiento de la sesión; 5 en cualquier otro caso. */
export function tamanoLeccion(momento: Momento | null): number {
  return momento === "calentamiento" ? 3 : 5;
}

// Estilo -----------------------------------------------------------------------------------------

/**
 * Cómo se muestra la pregunta, sin cambiar el contrato:
 * - verdadero_falso: tarjeta que se desliza (con la escena arriba si trae imagen);
 * - imagen: opción múltiple con escena;
 * - chat: opción múltiple cuyas opciones son frases entre comillas («…» o "…"): elegir qué decirle al ciudadano;
 * - caso: cualquier otra opción múltiple, con un personaje que piensa.
 */
export type EstiloPregunta = "verdadero_falso" | "imagen" | "chat" | "caso";

const COMILLAS = /^\s*[«"“]/;

export function estiloPregunta(pregunta: Pick<Pregunta, "tipo" | "imagen" | "opciones">): EstiloPregunta {
  if (pregunta.tipo === "verdadero_falso") return "verdadero_falso";
  if (pregunta.imagen) return "imagen";
  if (pregunta.opciones.length > 0 && pregunta.opciones.every((o) => COMILLAS.test(o))) return "chat";
  return "caso";
}

/** Índice de «Verdadero» o «Falso» según el texto de las opciones (si no aparece, 0 y 1). */
export function indiceVerdaderoFalso(opciones: readonly string[], valor: boolean): number {
  const buscado = valor ? "verdadero" : "falso";
  const i = opciones.findIndex((o) => o.trim().toLocaleLowerCase("es-CO").startsWith(buscado));
  return i >= 0 ? i : valor ? 0 : 1;
}

// Racha ------------------------------------------------------------------------------------------

/** «¡3 seguidas!» al llegar a 3, a 5 y luego cada 5 (10, 15…). null en los demás casos. */
export function mensajeRacha(racha: number): string | null {
  if (racha === 3 || (racha >= 5 && racha % 5 === 0)) return `¡${racha} seguidas!`;
  return null;
}

// Cola de la lección -----------------------------------------------------------------------------

/** Una pregunta fallada que vuelve al final. Se califica en el front con `resultado.indice_correcto`. */
export type Repaso = { pregunta: Pregunta; resultado: ResultadoPregunta; vueltas: number };

/** Cuántas veces puede volver una misma pregunta fallada (para que la lección siempre termine). */
export const MAX_VUELTAS = 2;

export type EstadoLeccion = {
  /** Preguntas nuevas que se piden a la API. */
  meta: number;
  /** Ids respondidas por primera vez, en orden (van a POST /v1/juegos/pregunta_manual/leccion). */
  respondidas: string[];
  aciertosPrimera: number;
  /** Falladas por repetir, en orden. */
  cola: Repaso[];
  racha: number;
  mejorRacha: number;
  /** La API dijo NO_ENCONTRADO: no hay más preguntas nuevas por hoy. */
  sinMas: boolean;
};

export function crearLeccion(meta: number): EstadoLeccion {
  return { meta, respondidas: [], aciertosPrimera: 0, cola: [], racha: 0, mejorRacha: 0, sinMas: false };
}

function conRacha(estado: EstadoLeccion, acierto: boolean): Pick<EstadoLeccion, "racha" | "mejorRacha"> {
  const racha = acierto ? estado.racha + 1 : 0;
  return { racha, mejorRacha: Math.max(estado.mejorRacha, racha) };
}

/** Respuesta a una pregunta nueva (calificada por la API). Si falló, la pregunta va al final de la cola. */
export function registrarNueva(estado: EstadoLeccion, pregunta: Pregunta, resultado: ResultadoPregunta): EstadoLeccion {
  const acierto = resultado.correcta;
  return {
    ...estado,
    ...conRacha(estado, acierto),
    respondidas: [...estado.respondidas, pregunta.id],
    aciertosPrimera: estado.aciertosPrimera + (acierto ? 1 : 0),
    cola: acierto ? estado.cola : [...estado.cola, { pregunta, resultado, vueltas: 0 }],
  };
}

/** Califica un repaso en el front, sin volver a llamar a la API. */
export function calificarRepaso(repaso: Repaso, elegida: number): boolean {
  return elegida === repaso.resultado.indice_correcto;
}

/** Respuesta al primer repaso de la cola. Si vuelve a fallar, regresa al final (hasta MAX_VUELTAS). */
export function registrarRepaso(estado: EstadoLeccion, acierto: boolean): EstadoLeccion {
  const [primero, ...resto] = estado.cola;
  if (!primero) return estado;
  const vueltas = primero.vueltas + 1;
  const vuelve = !acierto && vueltas < MAX_VUELTAS;
  return { ...estado, ...conRacha(estado, acierto), cola: vuelve ? [...resto, { ...primero, vueltas }] : resto };
}

/** La API ya no tiene preguntas nuevas: la lección sigue con los repasos y termina. */
export function marcarSinMas(estado: EstadoLeccion): EstadoLeccion {
  return { ...estado, sinMas: true };
}

export type Paso = { tipo: "nueva"; numero: number } | { tipo: "repaso"; repaso: Repaso } | { tipo: "fin" };

/** Qué sigue: otra pregunta nueva, un repaso o el final. */
export function siguientePaso(estado: EstadoLeccion): Paso {
  if (!estado.sinMas && estado.respondidas.length < estado.meta) return { tipo: "nueva", numero: estado.respondidas.length };
  const repaso = estado.cola[0];
  if (repaso) return { tipo: "repaso", repaso };
  return { tipo: "fin" };
}

/** Avance para la barra: hechas y cuántas quedan (nuevas por pedir más repasos pendientes). */
export function avanceLeccion(estado: EstadoLeccion, pasosHechos: number): { hechas: number; total: number } {
  const nuevasQuedan = estado.sinMas ? 0 : Math.max(0, estado.meta - estado.respondidas.length);
  return { hechas: pasosHechos, total: pasosHechos + nuevasQuedan + estado.cola.length };
}

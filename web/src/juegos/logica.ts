// Funciones puras de los juegos rápidos: nombres de habilidades, cita del Manual, ánimo del Termómetro y orden de
// La fila. Sin React, para probarlas solas (logica.test.ts).
import type { Fuente, JuegoTermometro, Momento, NodoTermometro } from "./tipos";

// Habilidades ------------------------------------------------------------------------------------

/** Las diez habilidades (SPEC §4, «Dos ejes») con su nombre para la pantalla. */
export const NOMBRES_HABILIDAD: Readonly<Record<string, string>> = {
  protocolos_atencion: "Protocolos de atención",
  atencion_diferencial: "Atención diferencial",
  gestion_peticiones: "Gestión de peticiones",
  lenguaje_claro: "Lenguaje claro",
  empatia: "Empatía",
  manejo_conflicto: "Manejo de conflicto",
  autocuidado: "Autocuidado",
  orientacion_ciudadania: "Orientación a la ciudadanía",
  trabajo_equipo: "Trabajo en equipo",
  adaptacion_aprendizaje: "Adaptación al cambio y aprendizaje continuo",
};

/** Nombre legible; si llega un id desconocido, lo muestra sin guiones bajos. */
export function nombreHabilidad(id: string): string {
  return NOMBRES_HABILIDAD[id] ?? id.replace(/_/g, " ");
}

// Parámetros de la URL ---------------------------------------------------------------------------

const MOMENTOS: readonly string[] = ["calentamiento", "reto", "bonus"] satisfies Momento[];

/** `momento` válido o null (cualquier otro valor se ignora). */
export function leerMomento(valor: string | null): Momento | null {
  return valor && MOMENTOS.includes(valor) ? (valor as Momento) : null;
}

/** `habilidad` solo si es una de las diez; así no se manda basura a la API. */
export function leerHabilidad(valor: string | null): string | null {
  return valor && valor in NOMBRES_HABILIDAD ? valor : null;
}

/** Ruta del juego con sus parámetros, p. ej. "/v1/juegos/la_fila/siguiente?habilidad=empatia". */
export function conHabilidad(ruta: string, habilidad: string | null): string {
  return habilidad ? `${ruta}?habilidad=${encodeURIComponent(habilidad)}` : ruta;
}

/** A dónde vuelve un juego abierto desde la sesión del día. */
export function rutaSesionHecha(momento: Momento): string {
  return `/sesion?hecho=${momento}`;
}

// Cita del Manual --------------------------------------------------------------------------------

export type CitaManual = { etiqueta: string; cita: string | null; referencia: string | null };

/**
 * La primera fuente del Manual (si no hay, la primera que haya) como «Lo dice el Manual, p. 12» con su cita literal.
 * null si no hay fuentes.
 */
export function citaManual(fuentes: ReadonlyArray<Fuente | null | undefined>): CitaManual | null {
  const validas = fuentes.filter((f): f is Fuente => Boolean(f));
  const fuente = validas.find((f) => f.tipo === "manual") ?? validas[0];
  if (!fuente) return null;
  const cita = fuente.texto?.trim() || null;
  if (fuente.tipo !== "manual") {
    return { etiqueta: "Lo dice la fuente", cita, referencia: fuente.referencia || null };
  }
  const partes: string[] = [];
  if (fuente.pagina != null) partes.push(`p. ${fuente.pagina}`);
  if (fuente.capitulo) partes.push(`cap. ${fuente.capitulo}`);
  const etiqueta = partes.length ? `Lo dice el Manual, ${partes.join(", ")}` : "Lo dice el Manual";
  return { etiqueta, cita, referencia: fuente.referencia || null };
}

// Termómetro -------------------------------------------------------------------------------------

export const ANIMO_MIN = 0;
export const ANIMO_MAX = 100;

/** El ánimo siempre queda entre 0 y 100 (igual que api/app/juegos/calificar.py). */
export function acotarAnimo(animo: number): number {
  return Math.max(ANIMO_MIN, Math.min(ANIMO_MAX, Math.round(animo)));
}

export type CaraAnimo = { emoji: string; texto: string };

/** Cara y estado del ciudadano según el ánimo: 😡 < 20, 😠 < 40, 😐 < 60, 🙂 < 80, 😊 desde 80. */
export function caraDeAnimo(animo: number): CaraAnimo {
  const a = acotarAnimo(animo);
  if (a < 20) return { emoji: "😡", texto: "Muy molesto" };
  if (a < 40) return { emoji: "😠", texto: "Molesto" };
  if (a < 60) return { emoji: "😐", texto: "Neutral" };
  if (a < 80) return { emoji: "🙂", texto: "Tranquilo" };
  return { emoji: "😊", texto: "Contento" };
}

/** «+25», «−20» (con signo menos tipográfico) o «±0». */
export function textoEfecto(efecto: number): string {
  if (efecto > 0) return `+${efecto}`;
  if (efecto < 0) return `−${Math.abs(efecto)}`;
  return "±0";
}

export type PasoConversacion = { nodo: NodoTermometro; opcionId: string; texto: string; efecto: number; animo: number };

export type EstadoConversacion = {
  /** Nodo en el que está la conversación (el último, si terminó). */
  actual: NodoTermometro;
  animo: number;
  pasos: PasoConversacion[];
  terminada: boolean;
};

/**
 * Recorre el árbol desde `inicio` con las opciones elegidas. Lanza Error si una opción no existe en su nodo o si el
 * árbol tiene un camino roto (el front solo ofrece opciones del nodo actual, así que no debería pasar).
 */
export function recorrerConversacion(juego: JuegoTermometro, elegidas: readonly string[]): EstadoConversacion {
  const nodos = new Map(juego.nodos.map((n) => [n.id, n]));
  let actual = nodos.get(juego.inicio);
  if (!actual) throw new Error("El caso no tiene nodo de inicio.");
  let animo = acotarAnimo(juego.animo_inicial);
  const pasos: PasoConversacion[] = [];
  for (const opcionId of elegidas) {
    if (actual.fin) throw new Error("La conversación ya había terminado.");
    const opcion = actual.opciones.find((o) => o.id === opcionId);
    if (!opcion) throw new Error(`No existe la opción ${opcionId}.`);
    animo = acotarAnimo(animo + opcion.efecto);
    pasos.push({ nodo: actual, opcionId, texto: opcion.texto, efecto: opcion.efecto, animo });
    const siguiente = nodos.get(opcion.va_a);
    if (!siguiente) throw new Error("El caso tiene un camino roto.");
    actual = siguiente;
  }
  return { actual, animo, pasos, terminada: actual.fin };
}

// La fila ----------------------------------------------------------------------------------------

/**
 * Ordenar tocando: si la persona no tiene número, recibe el siguiente; si ya lo tiene, se quita y las demás se
 * renumeran (el orden es la posición en la lista).
 */
export function tocarPersona(orden: readonly string[], id: string): string[] {
  return orden.includes(id) ? orden.filter((x) => x !== id) : [...orden, id];
}

/** Sube (−1) o baja (+1) a una persona ya numerada. Fuera de rango, no cambia nada. */
export function moverPersona(orden: readonly string[], id: string, delta: -1 | 1): string[] {
  const i = orden.indexOf(id);
  const j = i + delta;
  if (i < 0 || j < 0 || j >= orden.length) return [...orden];
  const copia = [...orden];
  [copia[i], copia[j]] = [copia[j]!, copia[i]!];
  return copia;
}

/** Número de turno (1, 2, …) o null si todavía no lo tiene. */
export function numeroDe(orden: readonly string[], id: string): number | null {
  const i = orden.indexOf(id);
  return i < 0 ? null : i + 1;
}

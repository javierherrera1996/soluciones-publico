// Avisos breves («Toaster»): una cola global, sin contexto, para que cualquier pantalla pueda avisar «Guardado»,
// «+N XP» o «Insignia desbloqueada: …» sin bloquear nada. <ZonaAvisos /> (en App.tsx) los muestra.
export type TonoAviso = "exito" | "info" | "logro";

export type Aviso = { id: number; texto: string; detalle?: string; tono: TonoAviso };

export const DURACION_AVISO_MS = 4000;
const MAXIMO = 3;

let avisos: readonly Aviso[] = [];
let siguienteId = 1;
const oyentes = new Set<() => void>();
const relojes = new Map<number, ReturnType<typeof setTimeout>>();

function emitir() {
  for (const oyente of oyentes) oyente();
}

/** Muestra un aviso que se cierra solo en unos 4 s. Devuelve su id, por si hay que cerrarlo antes. */
export function avisar(texto: string, opciones: { detalle?: string; tono?: TonoAviso; duracionMs?: number } = {}): number {
  const id = siguienteId++;
  const nuevo: Aviso = { id, texto, detalle: opciones.detalle, tono: opciones.tono ?? "exito" };
  // Si ya está el mismo texto, no se repite: se reemplaza (p. ej. dos «Guardado» seguidos).
  avisos = [...avisos.filter((a) => a.texto !== texto), nuevo].slice(-MAXIMO);
  relojes.set(id, setTimeout(() => cerrarAviso(id), opciones.duracionMs ?? DURACION_AVISO_MS));
  emitir();
  return id;
}

export function cerrarAviso(id: number): void {
  const reloj = relojes.get(id);
  if (reloj) clearTimeout(reloj);
  relojes.delete(id);
  if (!avisos.some((a) => a.id === id)) return;
  avisos = avisos.filter((a) => a.id !== id);
  emitir();
}

/** Para las pruebas: vacía la cola. */
export function limpiarAvisos(): void {
  for (const reloj of relojes.values()) clearTimeout(reloj);
  relojes.clear();
  avisos = [];
  emitir();
}

export function suscribirAvisos(oyente: () => void): () => void {
  oyentes.add(oyente);
  return () => oyentes.delete(oyente);
}

export function avisosActuales(): readonly Aviso[] {
  return avisos;
}

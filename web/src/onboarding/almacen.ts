// Bienvenida (onboarding) de la primera vez. La fuente de verdad del registro (nombre, entidad, canal y
// autorización de datos) es la API: GET/PUT /v1/yo/registro (ver registro.ts). Aquí solo queda:
// - en localStorage, si ya vio la intro (para no repetirle los pasos 1 y 2);
// - en memoria, si eligió «Ahora no» en esta visita (la próxima vez que abra la app se lo vuelve a pedir) o si
//   pidió «Ver de nuevo la bienvenida» desde Perfil.

export const CANALES = [
  { valor: "presencial", etiqueta: "Presencial" },
  { valor: "telefonico", etiqueta: "Telefónico" },
  { valor: "virtual", etiqueta: "Virtual" },
  { valor: "escrito", etiqueta: "Escrito" },
] as const;

export type Canal = (typeof CANALES)[number]["valor"];

export type DatosBienvenida = {
  /** true cuando ya vio la intro (pasos 1 y 2): si el registro sigue pendiente, la bienvenida abre en «Tu registro». */
  visto: boolean;
  /** «Ahora no» en esta visita: no la muestra hasta que vuelva a abrir la app. */
  pospuesta: boolean;
  /** «Ver de nuevo la bienvenida» (Perfil): la muestra desde el paso 1 aunque el registro esté completo. */
  forzada: boolean;
};

/** En las pruebas la bienvenida no se muestra (las de otras pantallas no la esperan); sus pruebas la activan. */
export const ajustesBienvenida = { activa: import.meta.env.MODE !== "test" };

export const claveBienvenida = (usuarioId: string) => `cuidadores-play:bienvenida:${usuarioId}`;

const oyentes = new Set<() => void>();
const avisar = () => oyentes.forEach((oyente) => oyente());
const pospuestas = new Set<string>();
const forzadas = new Set<string>();

export function escucharBienvenida(oyente: () => void): () => void {
  oyentes.add(oyente);
  return () => oyentes.delete(oyente);
}

function vioIntro(usuarioId: string): boolean {
  try {
    const crudo = localStorage.getItem(claveBienvenida(usuarioId));
    return crudo ? (JSON.parse(crudo) as { visto?: unknown }).visto === true : false;
  } catch {
    return false;
  }
}

export function leerBienvenida(usuarioId: string): DatosBienvenida {
  return { visto: vioIntro(usuarioId), pospuesta: pospuestas.has(usuarioId), forzada: forzadas.has(usuarioId) };
}

/** Firma de lo guardado: cambia cuando cambia algo (para useSyncExternalStore). */
export function firmaBienvenida(usuarioId: string): string {
  const d = leerBienvenida(usuarioId);
  return `${d.visto}|${d.pospuesta}|${d.forzada}`;
}

function marcarVisto(usuarioId: string): void {
  try {
    localStorage.setItem(claveBienvenida(usuarioId), JSON.stringify({ visto: true }));
  } catch {
    // Sin almacenamiento (modo privado estricto): la intro puede volver a salir; no es grave.
  }
}

/** Terminó la bienvenida (registro guardado) o pasó de la intro al registro. */
export function terminarIntro(usuarioId: string): void {
  marcarVisto(usuarioId);
  forzadas.delete(usuarioId);
  avisar();
}

/** «Ahora no»: el registro queda pendiente y la bienvenida vuelve la próxima vez que abra la app. */
export function posponerBienvenida(usuarioId: string): void {
  marcarVisto(usuarioId);
  forzadas.delete(usuarioId);
  pospuestas.add(usuarioId);
  avisar();
}

/** «Ver de nuevo la bienvenida» (Perfil): la vuelve a mostrar desde el paso 1. */
export function reiniciarBienvenida(usuarioId: string): void {
  try {
    localStorage.removeItem(claveBienvenida(usuarioId));
  } catch {
    // nada
  }
  pospuestas.delete(usuarioId);
  forzadas.add(usuarioId);
  avisar();
}

/** Para pruebas: olvida lo que está en memoria. */
export function reiniciarMemoriaBienvenida(): void {
  pospuestas.clear();
  forzadas.clear();
  avisar();
}

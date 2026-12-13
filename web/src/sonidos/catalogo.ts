/**
 * Los sonidos de la app (web/public/sonidos/<nombre>.mp3), generados con IA (ElevenLabs): ver CREDITOS.md allí.
 * Cristalinos y suaves, como el vidrio de la vista. `volumen` va de 0 a 1 sobre el archivo ya normalizado.
 * Las celebraciones comparten un canal: si ya suena una de igual o mayor `prioridad`, la nueva no suena; si la que
 * suena es menor, se corta. Así la meta, el nivel y el final de la sesión no se pisan.
 */
export type NombreSonido =
  | "acierto"
  | "error"
  | "insignia"
  | "subir_nivel"
  | "meta_cumplida"
  | "racha"
  | "xp"
  | "empezar"
  | "siguiente"
  | "sesion_completada"
  | "toque"
  | "notificacion";

export type DefinicionSonido = { volumen: number; prioridad?: number };

export const CATALOGO: Readonly<Record<NombreSonido, DefinicionSonido>> = {
  acierto: { volumen: 0.8 },
  error: { volumen: 0.7 },
  insignia: { volumen: 0.8, prioridad: 4 },
  subir_nivel: { volumen: 0.8, prioridad: 5 },
  meta_cumplida: { volumen: 0.8, prioridad: 3 },
  racha: { volumen: 0.7, prioridad: 2 },
  xp: { volumen: 0.6, prioridad: 1 },
  empezar: { volumen: 0.6 },
  siguiente: { volumen: 0.5 },
  sesion_completada: { volumen: 0.85, prioridad: 6 },
  toque: { volumen: 0.35 },
  notificacion: { volumen: 0.6 },
};

export const NOMBRES_SONIDO = Object.keys(CATALOGO) as NombreSonido[];

export function urlSonido(nombre: NombreSonido): string {
  const base = typeof import.meta.env?.BASE_URL === "string" ? import.meta.env.BASE_URL : "/";
  return `${base.endsWith("/") ? base : `${base}/`}sonidos/${nombre}.mp3`;
}

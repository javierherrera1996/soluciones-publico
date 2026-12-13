// Textos del banco de preguntas (español de Colombia). El color de cada insignia siempre va con su texto.
import type { ColorPill } from "../componentes/Pill";
import { nombreHabilidad } from "../practica/textos";
import type { EstadoPregunta, GrupoHabilidad, OrigenPregunta, TipoFuente, TipoPregunta } from "./tipos";

export const ESTADOS: Record<EstadoPregunta, { nombre: string; plural: string; color: ColorPill }> = {
  borrador: { nombre: "Borrador", plural: "Borradores", color: "naranja" },
  aprobada: { nombre: "Aprobada", plural: "Aprobadas", color: "verde" },
  descartada: { nombre: "Descartada", plural: "Descartadas", color: "gris" },
};

export const ORIGENES: Record<OrigenPregunta, { nombre: string; largo: string; color: ColorPill }> = {
  semilla: { nombre: "Semilla", largo: "Semilla (cursos de ejemplo)", color: "azul" },
  manual: { nombre: "Manual", largo: "Escrita por un admin", color: "gris" },
  ia: { nombre: "IA", largo: "Propuesta por la IA", color: "morado" },
};

export const GRUPOS: Record<GrupoHabilidad, string> = {
  tecnica: "Técnica",
  socioemocional: "Socioemocional",
  estrategica: "Estratégica",
};

export const TIPOS: Record<TipoPregunta, string> = {
  opcion_multiple: "Opción múltiple",
  verdadero_falso: "Verdadero o falso",
};

export const TIPOS_FUENTE: Record<TipoFuente, string> = {
  manual: "Manual de Servicio",
  documento: "Documento subido",
  otra: "Otra fuente",
};

/**
 * Las diez habilidades del motor (tabla `habilidades`, migración 0007) y su dimensión, en el orden de
 * api/app/motor/habilidades.py. El grupo de una pregunta sale de su habilidad (migración 0009): el formulario no lo
 * pide. La API no tiene una ruta para listarlas: el formulario ofrece estas y las que ya aparezcan en el banco.
 */
export const DIMENSION_DE_HABILIDAD: Readonly<Record<string, GrupoHabilidad>> = {
  protocolos_atencion: "tecnica",
  atencion_diferencial: "tecnica",
  gestion_peticiones: "tecnica",
  lenguaje_claro: "tecnica",
  empatia: "socioemocional",
  manejo_conflicto: "socioemocional",
  autocuidado: "socioemocional",
  orientacion_ciudadania: "estrategica",
  trabajo_equipo: "estrategica",
  adaptacion_aprendizaje: "estrategica",
};

/** El grupo de una habilidad, o null si no es una de las diez. */
export function grupoDe(habilidad: string): GrupoHabilidad | null {
  return DIMENSION_DE_HABILIDAD[habilidad] ?? null;
}

export function habilidadesDisponibles(enElBanco: Iterable<string | null>): string[] {
  const todas = new Set<string>(Object.keys(DIMENSION_DE_HABILIDAD));
  for (const h of enElBanco) if (h) todas.add(h);
  return [...todas];
}

export { nombreHabilidad };

/** «A», «B», «C»… para nombrar las opciones. */
export const letra = (indice: number) => String.fromCharCode(65 + indice);

/** «1 pregunta», «3 preguntas». */
export function cuantas(n: number): string {
  return `${n} ${n === 1 ? "pregunta" : "preguntas"}`;
}

const FECHA = new Intl.DateTimeFormat("es-CO", { day: "numeric", month: "short", year: "numeric" });

/** «12 de dic de 2026». Si la fecha no se puede leer, la deja como llegó. */
export function fechaCorta(iso: string): string {
  const fecha = new Date(iso);
  return Number.isNaN(fecha.getTime()) ? iso : FECHA.format(fecha).replace(/\./g, "");
}

/** Dirección de una imagen: las de /preguntas/ están en web/public, bajo la base de la app; las https, tal cual. */
export function urlImagen(url: string): string {
  if (!url.startsWith("/")) return url;
  return `${import.meta.env.BASE_URL.replace(/\/+$/, "")}${url}`;
}

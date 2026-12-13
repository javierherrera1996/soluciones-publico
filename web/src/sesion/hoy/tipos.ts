// La sesión diaria (contratos/schemas/sesion_hoy.schema.json) y el progreso por dimensión (dominio_dimensiones).
import { ErrorApi, MENSAJE_INESPERADO } from "../../lib/api";

export type Momento = "calentamiento" | "reto" | "bonus";
export type JuegoSesion = "pregunta_manual" | "que_le_falto" | "la_fila" | "termometro" | "conversacion" | "traducelo_claro";
export type TipoJuego = "rapido" | "decidir" | "producir";
export type Dimension = "tecnica" | "socioemocional" | "estrategica";
export type Nivel = "aprendiendo" | "en_camino" | "dominada";

export const MOMENTOS: readonly Momento[] = ["calentamiento", "reto", "bonus"];

export type MomentoSesion = {
  momento: Momento;
  juego: JuegoSesion;
  tipo: TipoJuego;
  habilidad_id: string;
  habilidad: string;
  dimension: Dimension;
  p_dominio: number;
  motivo: "repaso" | "mas_debil";
  ruta: string;
  estado: "pendiente" | "hecho";
  xp_doble: boolean;
  cantidad: number;
};

export type SesionHoy = {
  fecha: string;
  momentos: MomentoSesion[];
  hechos: number;
  total: number;
  completa: boolean;
  pausa_activa: { ruta: string; motivo: string } | null;
};

export type HabilidadDeDimension = { id: string; nombre: string; p_dominio: number; nivel: Nivel; intentos: number };

export type DimensionDominio = {
  id: Dimension;
  nombre: string;
  avance: number;
  nivel: Nivel;
  habilidades: HabilidadDeDimension[];
};

export type DominioDimensiones = { dimensiones: DimensionDominio[]; mas_debil: Dimension };

const esObjeto = (x: unknown): x is Record<string, unknown> => typeof x === "object" && x !== null;
const esProporcion = (x: unknown): x is number => typeof x === "number" && x >= 0 && x <= 1;
const fueraDeContrato = () => new ErrorApi("INESPERADO", MENSAJE_INESPERADO, true, 200);

/** Revisa lo mínimo para pintar la sesión: tres momentos en orden, cada uno con su ruta interna. */
export function comprobarSesionHoy(datos: unknown): SesionHoy {
  if (!esObjeto(datos) || typeof datos.fecha !== "string" || !Array.isArray(datos.momentos)) throw fueraDeContrato();
  const momentos = datos.momentos as unknown[];
  const bien =
    momentos.length === MOMENTOS.length &&
    momentos.every(
      (m, i) =>
        esObjeto(m) &&
        m.momento === MOMENTOS[i] &&
        typeof m.ruta === "string" &&
        m.ruta.startsWith("/") &&
        !m.ruta.startsWith("//") &&
        typeof m.habilidad === "string" &&
        esProporcion(m.p_dominio) &&
        (m.estado === "pendiente" || m.estado === "hecho"),
    );
  if (!bien) throw fueraDeContrato();
  return datos as SesionHoy;
}

/** Revisa lo mínimo para pintar los anillos: dimensiones con avance entre 0 y 1 y sus habilidades. */
export function comprobarDominioDimensiones(datos: unknown): DominioDimensiones {
  if (!esObjeto(datos) || !Array.isArray(datos.dimensiones)) throw fueraDeContrato();
  const bien = (datos.dimensiones as unknown[]).every(
    (d) => esObjeto(d) && typeof d.id === "string" && esProporcion(d.avance) && Array.isArray(d.habilidades),
  );
  if (!bien) throw fueraDeContrato();
  return datos as DominioDimensiones;
}

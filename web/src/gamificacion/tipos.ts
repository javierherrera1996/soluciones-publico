// Tipos de los contratos del hábito (contratos/schemas/gamificacion_*.schema.json y liga_*.schema.json).

export type Momento = "calentamiento" | "reto" | "bonus";
export type Division = "bronce" | "plata" | "oro" | "diamante";
export type Zona = "sube" | "baja" | "se_queda";

export type GamificacionEstado = {
  xp_total: number;
  xp_semana: number;
  xp_hoy: number;
  nivel: { numero: number; xp_desde: number; xp_hasta: number };
  racha: { dias: number; practico_hoy: boolean; record: number };
  meta_diaria: {
    momentos: { momento: Momento; hecho: boolean }[];
    hechos: number;
    total: 3;
    cumplida: boolean;
  };
  liga: { participa: boolean; division: Division | null; posicion: number | null; jugadores: number | null };
};

export type JugadorLiga = {
  posicion: number;
  alias: string;
  xp_semana: number;
  soy_yo: boolean;
  sintetico: boolean;
  zona: Zona;
};

export type LigaSemanal = {
  semana: string;
  cierra: string;
  participa: boolean;
  division: Division | null;
  grupo: number | null;
  cupos: { suben: number; bajan: number };
  jugadores: JugadorLiga[];
  anterior: { semana: string; division: Division; posicion: number | null; resultado: Zona } | null;
  hay_sinteticos: boolean;
};

export type PreferenciaLiga = { en_liga: boolean };

export type PausaCompletada = { momento?: Momento | null; segundos: number };

export const NOMBRE_DIVISION: Record<Division, string> = {
  bronce: "Bronce",
  plata: "Plata",
  oro: "Oro",
  diamante: "Diamante",
};

export const NOMBRE_MOMENTO: Record<Momento, string> = {
  calentamiento: "Calentamiento",
  reto: "Reto",
  bonus: "Bonus",
};

export function esMomento(valor: unknown): valor is Momento {
  return valor === "calentamiento" || valor === "reto" || valor === "bonus";
}

export type ItemEncuesta = { id: "preparado" | "valorado" | "satisfecho"; texto: string };

export type EstadoEncuesta = {
  pendiente: boolean;
  motivo: "primera" | "seguimiento" | null;
  items: ItemEncuesta[];
  minimo: 1;
  maximo: 5;
  ultima: string | null;
  proxima: string | null;
};

export type RespuestaEncuesta = Partial<Record<ItemEncuesta["id"], number | null>> & { omitida?: boolean };

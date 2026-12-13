// Textos y pequeñas reglas de pantalla de los juegos con IA.
import { ErrorApi, MENSAJE_INESPERADO } from "../lib/api";
import { MOMENTOS, type Momento, type NivelAnimo, type ProblemaFrase } from "./tipos";

export const MAX_TEXTO = 1000;

/** Errores al abrir un juego en los que «Reintentar» no sirve: hay que volver otro día o avisar al equipo. */
export const SIN_REINTENTO: readonly string[] = ["NO_DISPONIBLE", "LIMITE", "NO_ENCONTRADO"];

/** El ánimo en palabras: el color de la barra siempre va con este texto. */
export const ANIMO: Record<NivelAnimo, { texto: string; color: "rojo" | "naranja" | "azul" | "verde" }> = {
  furioso: { texto: "Furioso", color: "rojo" },
  molesto: { texto: "Molesto", color: "naranja" },
  inquieto: { texto: "Inquieto", color: "naranja" },
  tranquilo: { texto: "Tranquilo", color: "azul" },
  contento: { texto: "Contento", color: "verde" },
};

export const CANAL: Record<string, string> = {
  ventanilla: "en la ventanilla",
  telefono: "por teléfono",
  digital: "por el chat",
};

export const HABILIDAD: Record<string, string> = {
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

export const PROBLEMA: Record<ProblemaFrase, string> = {
  jerga: "Palabras técnicas",
  siglas: "Siglas sin explicar",
  frase_larga: "Frase muy larga",
  voz_pasiva: "Voz pasiva («se informa», «fue trasladada»)",
  sin_paso_siguiente: "No dice qué sigue",
  lenguaje_no_incluyente: "Lenguaje no incluyente",
  tono_distante: "Tono distante",
};

/** Un puntaje de 0 a 1 en palabras, como la autoevaluación: Sí, A medias, No. */
export function nivelPuntaje(puntaje: number): { texto: string; color: "verde" | "naranja" | "rojo" } {
  if (puntaje >= 0.7) return { texto: "Bien", color: "verde" };
  if (puntaje >= 0.4) return { texto: "Por mejorar", color: "naranja" };
  return { texto: "Lo que faltó", color: "rojo" };
}

export const porcentaje = (valor: number) => `${Math.round(Math.max(0, Math.min(1, valor)) * 100)} %`;

/** `?momento=` solo si es uno de los tres de la sesión del día. */
export function leerMomento(valor: string | null): Momento | null {
  return MOMENTOS.includes(valor as Momento) ? (valor as Momento) : null;
}

/** Arma `?habilidad=&momento=` con lo que haya. */
export function consulta(habilidad: string | null, momento: Momento | null): string {
  const parametros = new URLSearchParams();
  if (habilidad) parametros.set("habilidad", habilidad);
  if (momento) parametros.set("momento", momento);
  const texto = parametros.toString();
  return texto ? `?${texto}` : "";
}

/** El título y el texto para un error de la IA, en palabras sencillas. El mensaje de la API ya viene en español. */
export function explicarError(error: unknown): { titulo: string; mensaje: string; reintentable: boolean } {
  if (!(error instanceof ErrorApi)) {
    return { titulo: "Algo salió mal", mensaje: MENSAJE_INESPERADO, reintentable: true };
  }
  const titulos: Partial<Record<string, string>> = {
    NO_DISPONIBLE: "La práctica con IA no está disponible",
    LIMITE: "Por hoy llegaste al máximo",
    LLM_NO_DISPONIBLE: "La IA tardó demasiado",
    SALIDA_INVALIDA: "No pudimos calificar esta vez",
    SESION_CERRADA: "Esta conversación ya terminó",
    NO_ENCONTRADO: "No encontramos lo que buscas",
    VALIDACION: "Revisa tu mensaje",
    SIN_CONEXION: "Sin conexión",
  };
  return { titulo: titulos[error.codigo] ?? "Algo salió mal", mensaje: error.message, reintentable: error.reintentable };
}

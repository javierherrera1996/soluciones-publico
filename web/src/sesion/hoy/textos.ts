// Textos de la sesión diaria y del progreso (español de Colombia). El color de cada dimensión siempre va con su nombre.
import type { ColorPill } from "../../componentes/Pill";
import type { Dimension, JuegoSesion, Momento, Nivel, TipoJuego } from "./tipos";

export const MOMENTO: Record<Momento, { numero: number; nombre: string; duracion: string }> = {
  calentamiento: { numero: 1, nombre: "Calentamiento", duracion: "1 min" },
  reto: { numero: 2, nombre: "Reto", duracion: "3 min" },
  bonus: { numero: 3, nombre: "Bonus", duracion: "1 min" },
};

export const JUEGO: Record<JuegoSesion, string> = {
  pregunta_manual: "Pregunta del Manual",
  que_le_falto: "¿Qué le faltó?",
  la_fila: "La fila",
  termometro: "Termómetro del ciudadano",
  conversacion: "Conversación con el ciudadano",
  traducelo_claro: "Tradúcelo claro",
};

/** El nombre del juego; si la API manda uno nuevo, se muestra tal cual. */
export function nombreJuego(juego: string): string {
  return JUEGO[juego as JuegoSesion] ?? juego;
}

export const TIPO: Record<TipoJuego, string> = { rapido: "Rápido", decidir: "Decidir", producir: "Producir" };

/** Técnicas azul, socioemocionales naranja, estratégicas morado (SPEC §15). */
export const DIMENSION: Record<Dimension, { nombre: string; color: ColorPill; variable: string }> = {
  tecnica: { nombre: "Técnicas", color: "azul", variable: "azul" },
  socioemocional: { nombre: "Socioemocionales", color: "naranja", variable: "naranja" },
  estrategica: { nombre: "Estratégicas", color: "morado", variable: "morado" },
};

export const NIVEL: Record<Nivel, string> = { aprendiendo: "Aprendiendo", en_camino: "En camino", dominada: "Dominada" };

/** 0,4567 → «46 %». */
export function porcentaje(p: number): string {
  return `${Math.round(Math.min(Math.max(p, 0), 1) * 100)} %`;
}

export function cantidadTexto(juego: JuegoSesion, cantidad: number): string {
  if (juego === "pregunta_manual") return cantidad === 1 ? "1 pregunta" : `${cantidad} preguntas`;
  return cantidad === 1 ? "1 ronda" : `${cantidad} rondas`;
}

export const MENSAJE_HECHO: Record<Momento, string> = {
  calentamiento: "¡Calentamiento listo! Sigue con el reto.",
  reto: "¡Reto superado!",
  bonus: "¡Bonus listo! Ganaste XP doble.",
};

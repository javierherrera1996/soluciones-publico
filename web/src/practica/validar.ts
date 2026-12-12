// Validación de la respuesta y revisión de lo que llega de la API antes de mostrarlo.
import { ErrorApi, MENSAJE_INESPERADO } from "../lib/api";
import type { EstadoJuego } from "../lib/tipos";
import { formatoNumero } from "./textos";
import type { Caso, RespuestaCreada } from "./tipos";

/** maxLength de `texto` en contratos/schemas/nueva_respuesta.schema.json. */
export const MAX_RESPUESTA = 2000;

/** null si la respuesta se puede enviar; si no, el mensaje para la persona. */
export function validarRespuesta(texto: string): string | null {
  const limpio = texto.trim();
  if (limpio.length === 0) return "Escribe tu respuesta antes de enviarla.";
  if (limpio.length > MAX_RESPUESTA) {
    return `Tu respuesta tiene ${formatoNumero(limpio.length)} caracteres. El máximo es ${formatoNumero(MAX_RESPUESTA)}.`;
  }
  return null;
}

function fueraDeContrato(): ErrorApi {
  return new ErrorApi("INESPERADO", MENSAJE_INESPERADO, true, 200);
}

const esObjeto = (x: unknown): x is Record<string, unknown> => typeof x === "object" && x !== null;
const esTexto = (x: unknown): x is string => typeof x === "string" && x.length > 0;
const esEntero = (x: unknown): x is number => typeof x === "number" && Number.isInteger(x) && x >= 0;

/** Revisa lo mínimo de EstadoJuego para pintar la racha y la meta; si no cumple, lanza ErrorApi INESPERADO. */
export function comprobarEstadoJuego(datos: unknown): EstadoJuego {
  if (!esObjeto(datos)) throw fueraDeContrato();
  const { racha, xp_total, xp_semana, xp_hoy, meta_diaria } = datos;
  if (![racha, xp_total, xp_semana, xp_hoy].every(esEntero) || !esEntero(meta_diaria) || meta_diaria < 1) {
    throw fueraDeContrato();
  }
  return datos as EstadoJuego;
}

export function comprobarCaso(datos: unknown): Caso {
  if (!esObjeto(datos) || ![datos.id, datos.titulo, datos.enunciado, datos.canal].every(esTexto)) throw fueraDeContrato();
  if (!Array.isArray(datos.habilidades)) throw fueraDeContrato();
  return datos as Caso;
}

export function comprobarRespuestaCreada(datos: unknown): RespuestaCreada {
  if (!esObjeto(datos) || !esTexto(datos.respuesta_id) || !esTexto(datos.respuesta_modelo)) throw fueraDeContrato();
  const rubrica = datos.rubrica;
  if (!esObjeto(rubrica) || !Array.isArray(rubrica.criterios) || rubrica.criterios.length === 0) throw fueraDeContrato();
  const criteriosValidos = rubrica.criterios.every(
    (c: unknown) =>
      esObjeto(c) &&
      esTexto(c.id) &&
      esTexto(c.nombre) &&
      esObjeto(c.anclas) &&
      esTexto(c.anclas["0"]) &&
      esTexto(c.anclas["0.5"]) &&
      esTexto(c.anclas["1"]),
  );
  if (!criteriosValidos) throw fueraDeContrato();
  return datos as RespuestaCreada;
}

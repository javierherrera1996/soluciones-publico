// Revisa lo mínimo de lo que llega de la API de juegos antes de pintarlo. Si no cumple, ErrorApi INESPERADO.
import { ErrorApi, MENSAJE_INESPERADO } from "../lib/api";
import type {
  JuegoConContenido,
  JuegoLaFila,
  JuegoQueLeFalto,
  JuegoTermometro,
  Pregunta,
  ResultadoLaFila,
  ResultadoLeccion,
  ResultadoPregunta,
  ResultadoQueLeFalto,
  ResultadoTermometro,
} from "./tipos";

function fueraDeContrato(): ErrorApi {
  return new ErrorApi("INESPERADO", MENSAJE_INESPERADO, true, 200);
}

const esObjeto = (x: unknown): x is Record<string, unknown> => typeof x === "object" && x !== null;
const esTexto = (x: unknown): x is string => typeof x === "string" && x.length > 0;
const esNumero = (x: unknown): x is number => typeof x === "number" && Number.isFinite(x);
const esLista = (x: unknown, minimo = 0): x is unknown[] => Array.isArray(x) && x.length >= minimo;

function comprobarBase(datos: unknown, juego: JuegoConContenido): Record<string, unknown> {
  if (!esObjeto(datos) || datos.juego !== juego || !esTexto(datos.id) || !esTexto(datos.titulo)) throw fueraDeContrato();
  if (!esLista(datos.habilidades)) throw fueraDeContrato();
  return datos;
}

function comprobarResultadoBase(datos: unknown, juego: JuegoConContenido): Record<string, unknown> {
  if (!esObjeto(datos) || datos.juego !== juego || !esNumero(datos.aciertos) || !esNumero(datos.total)) {
    throw fueraDeContrato();
  }
  if (!esLista(datos.habilidades)) throw fueraDeContrato();
  return datos;
}

export function comprobarQueLeFalto(datos: unknown): JuegoQueLeFalto {
  const d = comprobarBase(datos, "que_le_falto");
  if (!esTexto(d.enunciado) || !esTexto(d.respuesta_colega) || !esLista(d.opciones, 1)) throw fueraDeContrato();
  if (!d.opciones.every((o) => esObjeto(o) && esTexto(o.id) && esTexto(o.texto))) throw fueraDeContrato();
  return d as JuegoQueLeFalto;
}

export function comprobarTermometro(datos: unknown): JuegoTermometro {
  const d = comprobarBase(datos, "termometro");
  if (!esNumero(d.animo_inicial) || !esNumero(d.meta) || !esTexto(d.inicio) || !esLista(d.nodos, 1)) {
    throw fueraDeContrato();
  }
  const ids = new Set<string>();
  for (const n of d.nodos) {
    if (!esObjeto(n) || !esTexto(n.id) || !esTexto(n.ciudadano) || typeof n.fin !== "boolean" || !esLista(n.opciones)) {
      throw fueraDeContrato();
    }
    if (!n.opciones.every((o) => esObjeto(o) && esTexto(o.id) && esTexto(o.texto) && esNumero(o.efecto) && esTexto(o.va_a))) {
      throw fueraDeContrato();
    }
    ids.add(n.id);
  }
  if (!ids.has(d.inicio)) throw fueraDeContrato();
  return d as JuegoTermometro;
}

export function comprobarLaFila(datos: unknown): JuegoLaFila {
  const d = comprobarBase(datos, "la_fila");
  if (!esTexto(d.contexto) || !esLista(d.personas, 1)) throw fueraDeContrato();
  if (!d.personas.every((p) => esObjeto(p) && esTexto(p.id) && esTexto(p.descripcion) && esNumero(p.llegada))) {
    throw fueraDeContrato();
  }
  return d as JuegoLaFila;
}

export function comprobarResultadoQueLeFalto(datos: unknown): ResultadoQueLeFalto {
  const d = comprobarResultadoBase(datos, "que_le_falto");
  if (!esLista(d.opciones, 1) || !esTexto(d.explicacion) || !esLista(d.fuentes)) throw fueraDeContrato();
  return d as ResultadoQueLeFalto;
}

export function comprobarResultadoTermometro(datos: unknown): ResultadoTermometro {
  const d = comprobarResultadoBase(datos, "termometro");
  if (!esNumero(d.animo_final) || !esNumero(d.meta) || typeof d.gano !== "boolean" || !esLista(d.recorrido, 1)) {
    throw fueraDeContrato();
  }
  return d as ResultadoTermometro;
}

export function comprobarResultadoLaFila(datos: unknown): ResultadoLaFila {
  const d = comprobarResultadoBase(datos, "la_fila");
  if (!esLista(d.orden_correcto, 1) || !esLista(d.personas, 1) || !esTexto(d.regla)) throw fueraDeContrato();
  return d as ResultadoLaFila;
}

export function comprobarPregunta(datos: unknown): Pregunta {
  if (!esObjeto(datos) || !esTexto(datos.id) || !esTexto(datos.enunciado) || !esLista(datos.opciones, 2)) {
    throw fueraDeContrato();
  }
  if (datos.tipo !== "opcion_multiple" && datos.tipo !== "verdadero_falso") throw fueraDeContrato();
  if (!datos.opciones.every(esTexto)) throw fueraDeContrato();
  return datos as Pregunta;
}

export function comprobarResultadoPregunta(datos: unknown): ResultadoPregunta {
  if (!esObjeto(datos) || typeof datos.correcta !== "boolean" || !esNumero(datos.indice_correcto)) throw fueraDeContrato();
  if (!esLista(datos.fuentes)) throw fueraDeContrato();
  return { ...datos, explicacion: typeof datos.explicacion === "string" ? datos.explicacion : "" } as ResultadoPregunta;
}

export function comprobarResultadoLeccion(datos: unknown): ResultadoLeccion {
  if (!esObjeto(datos) || !esNumero(datos.aciertos) || !esNumero(datos.total) || !esLista(datos.habilidades)) {
    throw fueraDeContrato();
  }
  return datos as ResultadoLeccion;
}

// Datos de A4 · Documentos: GET y POST /v1/admin/documentos y POST /v1/admin/documentos/{id}/generar
// con React Query (SPEC §5.1 y §7).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ErrorApi, MENSAJE_INESPERADO } from "../lib/api";
import { useSesion } from "../sesion/sesion";
import type { Documento, ListaDocumentos, NuevoDocumento } from "./tipos";

export const RUTA_DOCUMENTOS = "/v1/admin/documentos";

/** Prefijo de la lista. Invalidarlo la vuelve a pedir. */
export const CLAVE_DOCUMENTOS = ["admin", "documentos"] as const;

/** Prefijo de las consultas del banco de preguntas (otra pantalla): se invalida al generar. */
export const CLAVE_PREGUNTAS = ["admin", "preguntas"] as const;

/** Largos máximos de `nuevo_documento`. */
export const MAX_TITULO = 200;
export const MAX_TEXTO = 200_000;

/** A dónde ir a revisar lo que propuso la IA (la pantalla del banco de preguntas). */
export const RUTA_BORRADORES_IA = "/preguntas?estado=borrador&origen=ia";

export const MENSAJE_DEMO = "La cuenta demo solo puede mirar, no cambiar.";
export const MENSAJE_IA_NO_DISPONIBLE = "La IA no está disponible ahora. Intenta más tarde.";

function esLista(datos: unknown): datos is ListaDocumentos {
  return typeof datos === "object" && datos !== null && Array.isArray((datos as ListaDocumentos).documentos);
}

function esDocumento(datos: unknown): datos is Documento {
  if (typeof datos !== "object" || datos === null) return false;
  const { id, estado, preguntas_generadas } = datos as Partial<Documento>;
  return typeof id === "string" && typeof estado === "string" && typeof preguntas_generadas === "number";
}

const reintentar = (intentos: number, error: Error) => error instanceof ErrorApi && error.reintentable && intentos < 2;

/** Lista de documentos, del más reciente al más viejo. */
export function useDocumentos() {
  const { api, perfil } = useSesion();
  return useQuery({
    queryKey: [...CLAVE_DOCUMENTOS, perfil?.id ?? null],
    queryFn: async () => {
      const datos = await api.get<unknown>(RUTA_DOCUMENTOS);
      if (!esLista(datos)) throw new ErrorApi("INESPERADO", MENSAJE_INESPERADO, true, 200);
      return datos;
    },
    enabled: Boolean(perfil),
    retry: reintentar,
  });
}

/** Cambia un documento en la lista guardada, sin esperar a pedirla otra vez. */
function ponerEnLista(lista: ListaDocumentos | undefined, documento: Documento): ListaDocumentos | undefined {
  if (!lista) return lista;
  const esta = lista.documentos.some((d) => d.id === documento.id);
  const documentos = esta
    ? lista.documentos.map((d) => (d.id === documento.id ? documento : d))
    : [documento, ...lista.documentos];
  return { documentos };
}

/** POST /v1/admin/documentos. El documento nuevo queda primero en la lista. */
export function useSubirDocumento() {
  const { api } = useSesion();
  const clienteQuery = useQueryClient();
  return useMutation<Documento, Error, NuevoDocumento>({
    mutationFn: async (nuevo) => {
      const datos = await api.post<unknown>(RUTA_DOCUMENTOS, nuevo);
      if (!esDocumento(datos)) throw new ErrorApi("INESPERADO", MENSAJE_INESPERADO, false, 201);
      return datos;
    },
    onSuccess: (documento) => {
      clienteQuery.setQueriesData<ListaDocumentos>({ queryKey: CLAVE_DOCUMENTOS }, (l) => ponerEnLista(l, documento));
      return clienteQuery.invalidateQueries({ queryKey: CLAVE_DOCUMENTOS });
    },
  });
}

/**
 * POST /v1/admin/documentos/{id}/generar. Tarda unos 30 segundos. Responde el documento: «listo» con las preguntas
 * sumadas, o «error» con el mensaje si la IA falló (eso no es un error de la solicitud). Mientras tanto, la lista
 * lo muestra «procesando». No se reintenta solo: cada intento llama a la IA.
 */
export function useGenerarPreguntas() {
  const { api } = useSesion();
  const clienteQuery = useQueryClient();
  return useMutation<Documento, Error, Documento>({
    mutationFn: async (documento) => {
      const datos = await api.post<unknown>(`${RUTA_DOCUMENTOS}/${encodeURIComponent(documento.id)}/generar`);
      if (!esDocumento(datos)) throw new ErrorApi("INESPERADO", MENSAJE_INESPERADO, true, 200);
      return datos;
    },
    onMutate: (documento) => {
      const procesando: Documento = { ...documento, estado: "procesando", error: null };
      clienteQuery.setQueriesData<ListaDocumentos>({ queryKey: CLAVE_DOCUMENTOS }, (l) => ponerEnLista(l, procesando));
    },
    onSuccess: (documento) => {
      clienteQuery.setQueriesData<ListaDocumentos>({ queryKey: CLAVE_DOCUMENTOS }, (l) => ponerEnLista(l, documento));
      void clienteQuery.invalidateQueries({ queryKey: CLAVE_PREGUNTAS });
    },
    // Si la solicitud falló, la lista que se ve dice «procesando» sin serlo: se pide de nuevo.
    onError: () => clienteQuery.invalidateQueries({ queryKey: CLAVE_DOCUMENTOS }),
  });
}

/** Qué decir cuando subir o generar falla: la IA apagada, la cuenta demo o el mensaje de la API. */
export function mensajeErrorDocumentos(error: unknown, esDemo: boolean): string {
  if (!(error instanceof ErrorApi)) return MENSAJE_INESPERADO;
  if (error.codigo === "NO_DISPONIBLE") return MENSAJE_IA_NO_DISPONIBLE;
  if (error.codigo === "SIN_PERMISO" && esDemo) return MENSAJE_DEMO;
  return error.message;
}

// Archivos -----------------------------------------------------------------------------------------

const EXTENSIONES = [".txt", ".md", ".markdown"];

/** Título sugerido a partir del nombre del archivo: «circular_horarios.md» → «circular horarios». */
export function tituloDeArchivo(nombre: string): string {
  const sinExtension = nombre.replace(/\.[^.]+$/, "");
  return sinExtension.replace(/[_-]+/g, " ").replace(/\s+/g, " ").trim().slice(0, MAX_TITULO);
}

/**
 * Lee un .txt o .md en el navegador (no se sube el archivo, solo su texto). Lanza un Error con un mensaje para
 * la pantalla si no es de texto o pasa del largo máximo.
 */
export async function leerArchivo(archivo: File): Promise<{ titulo: string; texto: string }> {
  const nombre = archivo.name.toLocaleLowerCase("es-CO");
  if (!EXTENSIONES.some((e) => nombre.endsWith(e))) {
    throw new Error("Solo se pueden leer archivos .txt o .md. Si es un PDF o un Word, copia el texto y pégalo.");
  }
  const texto = (await archivo.text()).replace(/^﻿/, "").replace(/\r\n?/g, "\n");
  if (!texto.trim()) throw new Error("El archivo está vacío.");
  if (texto.length > MAX_TEXTO) {
    throw new Error(`El archivo es muy largo: el máximo es ${MAX_TEXTO.toLocaleString("es-CO")} caracteres. Sube una parte.`);
  }
  return { titulo: tituloDeArchivo(archivo.name), texto };
}

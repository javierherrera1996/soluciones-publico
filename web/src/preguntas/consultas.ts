// Datos del banco de preguntas: GET, POST y PATCH /v1/admin/preguntas con React Query (SPEC §5.1, §7 y §14).
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { convertirError, ErrorApi, MENSAJE_INESPERADO } from "../lib/api";
import { useSesion } from "../sesion/sesion";
import type { CambioPregunta, FiltroPreguntas, ListaPreguntasAdmin, NuevaPregunta, PreguntaAdmin } from "./tipos";

/** Prefijo de las consultas de la lista. Invalidarlo refresca todos los filtros y el conteo. */
export const CLAVE_PREGUNTAS = ["admin", "preguntas"] as const;

/** Largo máximo del texto de búsqueda que acepta la API. */
export const MAX_BUSQUEDA = 100;

export const MENSAJE_DEMO = "La cuenta demo solo puede mirar el banco: no puede aprobar, descartar, editar ni crear preguntas.";

/** Ruta de la lista. Los filtros vacíos no se mandan: la API valida `estado` y `origen`, y uno vacío no es válido. */
export function rutaPreguntas({ estado, origen, q }: FiltroPreguntas): string {
  const parametros = new URLSearchParams();
  if (estado) parametros.set("estado", estado);
  if (origen) parametros.set("origen", origen);
  const texto = q.trim().slice(0, MAX_BUSQUEDA);
  if (texto) parametros.set("q", texto);
  const consulta = parametros.toString();
  return `/v1/admin/preguntas${consulta ? `?${consulta}` : ""}`;
}

function esLista(datos: unknown): datos is ListaPreguntasAdmin {
  if (typeof datos !== "object" || datos === null) return false;
  const { preguntas, conteo } = datos as Partial<ListaPreguntasAdmin>;
  return Array.isArray(preguntas) && typeof conteo === "object" && conteo !== null;
}

const reintentar = (intentos: number, error: Error) => error instanceof ErrorApi && error.reintentable && intentos < 2;

/** Preguntas con su conteo por estado. Mientras llega un filtro nuevo, deja ver la lista anterior. */
export function usePreguntas(filtro: FiltroPreguntas) {
  const { api, perfil } = useSesion();
  return useQuery({
    queryKey: [...CLAVE_PREGUNTAS, perfil?.id ?? null, filtro.estado ?? "todas", filtro.origen ?? "todos", filtro.q.trim()],
    queryFn: async () => {
      const datos = await api.get<unknown>(rutaPreguntas(filtro));
      if (!esLista(datos)) throw new ErrorApi("INESPERADO", MENSAJE_INESPERADO, true, 200);
      return datos;
    },
    enabled: Boolean(perfil),
    placeholderData: keepPreviousData,
    retry: reintentar,
  });
}

export type PedidoCambio = { id: string; cambio: CambioPregunta };

/** PATCH /v1/admin/preguntas/{id}: aprobar, descartar o editar. Al guardar, espera a que la lista se refresque. */
export function useCambiarPregunta() {
  const { api } = useSesion();
  const clienteQuery = useQueryClient();
  return useMutation<PreguntaAdmin, Error, PedidoCambio>({
    mutationFn: ({ id, cambio }) => api.patch<PreguntaAdmin>(`/v1/admin/preguntas/${encodeURIComponent(id)}`, cambio),
    onSuccess: () => clienteQuery.invalidateQueries({ queryKey: CLAVE_PREGUNTAS }),
    onError: (error) => {
      // Si la pregunta ya no existe, la lista que se ve está vieja.
      if (error instanceof ErrorApi && error.codigo === "NO_ENCONTRADO") {
        void clienteQuery.invalidateQueries({ queryKey: CLAVE_PREGUNTAS });
      }
    },
  });
}

/** POST /v1/admin/preguntas: un admin escribe una pregunta a mano. */
export function useCrearPregunta() {
  const { api } = useSesion();
  const clienteQuery = useQueryClient();
  return useMutation<PreguntaAdmin, Error, NuevaPregunta>({
    mutationFn: (nueva) => api.post<PreguntaAdmin>("/v1/admin/preguntas", nueva),
    onSuccess: () => clienteQuery.invalidateQueries({ queryKey: CLAVE_PREGUNTAS }),
  });
}

/** true si el mensaje es el genérico del front para ese estado HTTP (la respuesta no traía uno propio). */
function esMensajeGenerico(error: ErrorApi): boolean {
  return error.message === convertirError(error.estado, null).message;
}

/**
 * Qué decir cuando guardar falla. Se usa el mensaje de la API si trae uno propio (p. ej. «La cita no aparece tal
 * cual en su documento…»); si no, uno para el caso: la cuenta demo, la pregunta que ya no está o el error tal cual.
 */
export function mensajeError(error: unknown, esDemo: boolean): string {
  if (!(error instanceof ErrorApi)) return MENSAJE_INESPERADO;
  if (error.codigo === "SIN_PERMISO" && esMensajeGenerico(error)) {
    return esDemo ? MENSAJE_DEMO : "Tu rol no permite cambiar el banco de preguntas.";
  }
  if (error.codigo === "NO_ENCONTRADO" && esMensajeGenerico(error)) {
    return "No encontramos esta pregunta. Ya actualizamos la lista.";
  }
  return error.message;
}

// Datos de A2 · Usuarios y roles: GET y PATCH /v1/admin/usuarios con React Query (SPEC §5.1 y §14).
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { convertirError, ErrorApi, MENSAJE_INESPERADO } from "../lib/api";
import type { Perfil, Rol } from "../lib/tipos";
import { useSesion } from "../sesion/sesion";
import type { CambioRol, FiltroUsuarios, ListaUsuarios } from "./tipos";

/** Prefijo de las consultas de la lista. Invalidarlo refresca todas las pestañas y búsquedas. */
export const CLAVE_USUARIOS = ["admin", "usuarios"] as const;

/** Largo máximo del texto de búsqueda que acepta la API. */
export const MAX_BUSQUEDA = 100;

/** Espera corta antes de buscar, para no pedir a la API en cada tecla. */
export const ESPERA_BUSQUEDA = 300;

/** Cuánto se ve el aviso de «Listo» después de cambiar un rol. */
export const DURACION_AVISO = 6000;

export const MENSAJE_DEMO = "La cuenta demo solo puede mirar, no cambiar.";

/** Ruta de la lista. Los filtros vacíos no se mandan: la API valida `rol` y un `rol=` vacío no es válido. */
export function rutaUsuarios({ rol, q }: FiltroUsuarios): string {
  const parametros = new URLSearchParams();
  if (rol) parametros.set("rol", rol);
  const texto = q.trim().slice(0, MAX_BUSQUEDA);
  if (texto) parametros.set("q", texto);
  const consulta = parametros.toString();
  return `/v1/admin/usuarios${consulta ? `?${consulta}` : ""}`;
}

function esLista(datos: unknown): datos is ListaUsuarios {
  if (typeof datos !== "object" || datos === null) return false;
  const { usuarios, conteo } = datos as Partial<ListaUsuarios>;
  return Array.isArray(usuarios) && typeof conteo === "object" && conteo !== null;
}

const reintentar = (intentos: number, error: Error) => error instanceof ErrorApi && error.reintentable && intentos < 2;

/** Lista de personas con su conteo por rol. Mientras llega una búsqueda nueva, deja ver la anterior. */
export function useUsuarios(filtro: FiltroUsuarios) {
  const { api, perfil } = useSesion();
  return useQuery({
    queryKey: [...CLAVE_USUARIOS, perfil?.id ?? null, filtro.rol ?? "todos", filtro.q.trim()],
    queryFn: async () => {
      const datos = await api.get<unknown>(rutaUsuarios(filtro));
      if (!esLista(datos)) throw new ErrorApi("INESPERADO", MENSAJE_INESPERADO, true, 200);
      return datos;
    },
    enabled: Boolean(perfil),
    placeholderData: keepPreviousData,
    retry: reintentar,
  });
}

export type PedidoCambioRol = { id: string; rol: Rol };

/** PATCH /v1/admin/usuarios/{id}. Al guardar, espera a que la lista y el conteo se refresquen. */
export function useCambiarRol() {
  const { api } = useSesion();
  const clienteQuery = useQueryClient();
  return useMutation<Perfil, Error, PedidoCambioRol>({
    mutationFn: ({ id, rol }) => api.patch<Perfil>(`/v1/admin/usuarios/${encodeURIComponent(id)}`, { rol } satisfies CambioRol),
    onSuccess: () => clienteQuery.invalidateQueries({ queryKey: CLAVE_USUARIOS }),
    onError: (error) => {
      // Si la persona ya no existe, la lista que se ve está vieja.
      if (error instanceof ErrorApi && error.codigo === "NO_ENCONTRADO") {
        void clienteQuery.invalidateQueries({ queryKey: CLAVE_USUARIOS });
      }
    },
  });
}

/** true si el mensaje es el genérico del front para ese estado HTTP (la respuesta no traía uno propio). */
function esMensajeGenerico(error: ErrorApi): boolean {
  return error.message === convertirError(error.estado, null).message;
}

/**
 * Qué decir cuando el cambio de rol falla. Se usa el mensaje de la API si trae uno propio;
 * si no, uno para el caso: la cuenta demo, la persona que ya no está o el error tal cual.
 */
export function mensajeErrorCambioRol(error: unknown, esDemo: boolean): string {
  if (!(error instanceof ErrorApi)) return MENSAJE_INESPERADO;
  if (error.codigo === "SIN_PERMISO" && esMensajeGenerico(error)) {
    return esDemo ? MENSAJE_DEMO : "Tu rol no permite cambiar el rol de esta persona.";
  }
  if (error.codigo === "NO_ENCONTRADO" && esMensajeGenerico(error)) {
    return "No encontramos a esta persona. Ya actualizamos la lista.";
  }
  return error.message;
}

// Datos de la campana y de las preferencias con React Query (SPEC §5.1; contratos/README.md).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { ErrorApi, MENSAJE_INESPERADO } from "../lib/api";
import { useSesion } from "../sesion/sesion";
import { esNoDisponible, useClienteAvisos } from "./cliente";
import type { ClavePush, ListaNotificaciones, Notificacion, PreferenciasNotificacion } from "./tipos";

/** Prefijos de las consultas. Invalidar CLAVE_LISTA refresca la campana de quien esté adentro. */
export const CLAVE_LISTA = ["notificaciones", "lista"] as const;
export const CLAVE_PREFERENCIAS = ["notificaciones", "preferencias"] as const;
export const CLAVE_LLAVE_PUSH = ["notificaciones", "clave"] as const;

/** Cada cuánto se vuelve a pedir la lista mientras la pestaña está abierta. */
export const INTERVALO_AVISOS = 60_000;

/** Mensaje que manda el service worker (public/sw.js) a las pestañas abiertas cuando llega un push. */
export const MENSAJE_AVISO_NUEVO = "cuidadores-play:aviso-nuevo";

const inesperado = () => new ErrorApi("INESPERADO", MENSAJE_INESPERADO, true, 200);
const reintentar = (intentos: number, error: Error) => error instanceof ErrorApi && error.reintentable && intentos < 2;

function esLista(datos: unknown): datos is ListaNotificaciones {
  if (typeof datos !== "object" || datos === null) return false;
  const { notificaciones, sin_leer } = datos as Partial<ListaNotificaciones>;
  return Array.isArray(notificaciones) && typeof sin_leer === "number";
}

function esPreferencias(datos: unknown): datos is PreferenciasNotificacion {
  if (typeof datos !== "object" || datos === null) return false;
  const p = datos as Partial<PreferenciasNotificacion>;
  return (
    typeof p.recordatorio_activo === "boolean" &&
    typeof p.push_activo === "boolean" &&
    (p.hora_recordatorio === null || typeof p.hora_recordatorio === "number")
  );
}

/** GET /v1/notificaciones. Se refresca cada minuto, al volver a la pestaña y cuando llega un push. */
export function useAvisos() {
  const { api, perfil } = useSesion();
  const clienteQuery = useQueryClient();

  useEffect(() => {
    const sw = typeof navigator === "undefined" ? undefined : navigator.serviceWorker;
    if (!sw) return;
    const alRecibir = (evento: MessageEvent) => {
      if ((evento.data as { tipo?: unknown } | null)?.tipo === MENSAJE_AVISO_NUEVO) {
        void clienteQuery.invalidateQueries({ queryKey: CLAVE_LISTA });
      }
    };
    sw.addEventListener("message", alRecibir);
    return () => sw.removeEventListener("message", alRecibir);
  }, [clienteQuery]);

  return useQuery({
    queryKey: [...CLAVE_LISTA, perfil?.id ?? null],
    queryFn: async () => {
      const datos = await api.get<unknown>("/v1/notificaciones");
      if (!esLista(datos)) throw inesperado();
      return datos;
    },
    enabled: Boolean(perfil),
    refetchInterval: INTERVALO_AVISOS,
    refetchOnWindowFocus: true,
    retry: reintentar,
  });
}

type Contexto = { antes: Array<[readonly unknown[], ListaNotificaciones | undefined]> };

/** Pone `leida: true` en la caché (y baja el globo) antes de que responda la API; si falla, lo deshace. */
function useMarcarEnCache() {
  const clienteQuery = useQueryClient();
  return {
    async marcar(ids: string[]): Promise<Contexto> {
      await clienteQuery.cancelQueries({ queryKey: CLAVE_LISTA });
      const antes = clienteQuery.getQueriesData<ListaNotificaciones>({ queryKey: CLAVE_LISTA });
      for (const [clave, lista] of antes) {
        if (!lista) continue;
        const nuevas = lista.notificaciones.filter((n) => ids.includes(n.id) && !n.leida).length;
        clienteQuery.setQueryData<ListaNotificaciones>(clave, {
          notificaciones: lista.notificaciones.map((n) => (ids.includes(n.id) ? { ...n, leida: true } : n)),
          sin_leer: Math.max(0, lista.sin_leer - nuevas),
        });
      }
      return { antes };
    },
    deshacer(contexto: Contexto | undefined) {
      contexto?.antes.forEach(([clave, lista]) => clienteQuery.setQueryData(clave, lista));
    },
    refrescar: () => clienteQuery.invalidateQueries({ queryKey: CLAVE_LISTA }),
  };
}

/** POST /v1/notificaciones/{id}/leida. */
export function useMarcarLeida() {
  const { api } = useSesion();
  const cache = useMarcarEnCache();
  return useMutation<Notificacion, Error, string, Contexto>({
    mutationFn: (id) => api.post<Notificacion>(`/v1/notificaciones/${encodeURIComponent(id)}/leida`),
    onMutate: (id) => cache.marcar([id]),
    onError: (_error, _id, contexto) => cache.deshacer(contexto),
    onSettled: () => cache.refrescar(),
  });
}

/** «Marcar todas como leídas»: la API no tiene una ruta para todas, así que es un POST por cada una. */
export function useMarcarTodas() {
  const { api } = useSesion();
  const cache = useMarcarEnCache();
  return useMutation<void, Error, string[], Contexto>({
    mutationFn: async (ids) => {
      await Promise.all(ids.map((id) => api.post(`/v1/notificaciones/${encodeURIComponent(id)}/leida`)));
    },
    onMutate: (ids) => cache.marcar(ids),
    onError: (_error, _ids, contexto) => cache.deshacer(contexto),
    onSettled: () => cache.refrescar(),
  });
}

/** GET /v1/notificaciones/preferencias. */
export function usePreferencias() {
  const { api, perfil } = useSesion();
  return useQuery({
    queryKey: [...CLAVE_PREFERENCIAS, perfil?.id ?? null],
    queryFn: async () => {
      const datos = await api.get<unknown>("/v1/notificaciones/preferencias");
      if (!esPreferencias(datos)) throw inesperado();
      return datos;
    },
    enabled: Boolean(perfil),
    retry: reintentar,
  });
}

/** PUT /v1/notificaciones/preferencias con las tres preferencias. Guarda en la caché lo que devuelve la API. */
export function useGuardarPreferencias() {
  const { perfil } = useSesion();
  const cliente = useClienteAvisos();
  const clienteQuery = useQueryClient();
  return useMutation<PreferenciasNotificacion, Error, PreferenciasNotificacion>({
    mutationFn: async (preferencias) => {
      const datos = await cliente.put<unknown>("/v1/notificaciones/preferencias", preferencias);
      if (!esPreferencias(datos)) throw inesperado();
      return datos;
    },
    onSuccess: (guardadas) => clienteQuery.setQueryData([...CLAVE_PREFERENCIAS, perfil?.id ?? null], guardadas),
  });
}

function esClave(datos: unknown): datos is ClavePush {
  const clave = (datos as Partial<ClavePush> | null)?.clave_publica;
  return typeof clave === "string" && /^[A-Za-z0-9_-]+$/.test(clave);
}

/**
 * GET /v1/notificaciones/clave: la llave VAPID pública. Se pide antes de que la persona toque el interruptor,
 * para saber si el push está disponible (sin llaves, la API responde NO_DISPONIBLE y no se reintenta).
 */
export function useLlavePush(activa: boolean) {
  const { api, perfil } = useSesion();
  return useQuery({
    queryKey: [...CLAVE_LLAVE_PUSH],
    queryFn: async () => {
      const datos = await api.get<unknown>("/v1/notificaciones/clave");
      if (!esClave(datos)) throw inesperado();
      return datos.clave_publica;
    },
    enabled: activa && Boolean(perfil),
    staleTime: Infinity,
    retry: (intentos, error) => !esNoDisponible(error) && reintentar(intentos, error),
  });
}

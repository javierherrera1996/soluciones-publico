// Consultas del hábito con React Query: GET /v1/gamificacion, GET /v1/liga, PATCH /v1/liga/preferencia, POST /v1/pausa.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";
import { ErrorApi, MENSAJE_INESPERADO } from "../lib/api";
import { useSesion } from "../sesion/sesion";
import type { EstadoEncuesta, GamificacionEstado, LigaSemanal, PausaCompletada, PreferenciaLiga, RespuestaEncuesta } from "./tipos";

/** Las claves llevan el id de la persona para que dos cuentas en el mismo navegador no compartan caché. */
export const clavesGamificacion = {
  todo: ["gamificacion"] as const,
  estado: (usuarioId: string | null) => ["gamificacion", "estado", usuarioId] as const,
  liga: (usuarioId: string | null) => ["gamificacion", "liga", usuarioId] as const,
};

function reintentarSiSePuede(intentos: number, error: unknown): boolean {
  return error instanceof ErrorApi && error.reintentable && intentos < 2;
}

const esNumero = (v: unknown) => typeof v === "number" && Number.isFinite(v);

/** Revisa lo justo para pintar sin romperse; el contrato completo lo revisan las pruebas de la API. */
export function comprobarEstado(datos: unknown): GamificacionEstado {
  const e = datos as Partial<GamificacionEstado> | null;
  if (
    !e ||
    !esNumero(e.xp_total) ||
    !esNumero(e.xp_semana) ||
    !esNumero(e.xp_hoy) ||
    !esNumero(e.nivel?.numero) ||
    !esNumero(e.racha?.dias) ||
    !Array.isArray(e.meta_diaria?.momentos) ||
    typeof e.liga?.participa !== "boolean"
  ) {
    throw new ErrorApi("INESPERADO", MENSAJE_INESPERADO, false, 200);
  }
  return e as GamificacionEstado;
}

export function comprobarLiga(datos: unknown): LigaSemanal {
  const l = datos as Partial<LigaSemanal> | null;
  if (!l || typeof l.participa !== "boolean" || !Array.isArray(l.jugadores) || typeof l.cierra !== "string") {
    throw new ErrorApi("INESPERADO", MENSAJE_INESPERADO, false, 200);
  }
  return l as LigaSemanal;
}

/** GET /v1/gamificacion: XP, nivel, racha, meta diaria y resumen de la liga. */
export function useGamificacion(activa = true) {
  const { api, perfil } = useSesion();
  const usuarioId = perfil?.id ?? null;
  return useQuery({
    queryKey: clavesGamificacion.estado(usuarioId),
    queryFn: async () => comprobarEstado(await api.get<unknown>("/v1/gamificacion")),
    enabled: activa && usuarioId !== null && perfil?.rol === "usuario",
    staleTime: 5_000,
    retry: reintentarSiSePuede,
  });
}

/** GET /v1/liga: el grupo de la semana. */
export function useLiga() {
  const { api, perfil } = useSesion();
  const usuarioId = perfil?.id ?? null;
  return useQuery({
    queryKey: clavesGamificacion.liga(usuarioId),
    queryFn: async () => comprobarLiga(await api.get<unknown>("/v1/liga")),
    enabled: usuarioId !== null,
    staleTime: 15_000,
    retry: reintentarSiSePuede,
  });
}

/** PATCH /v1/liga/preferencia: aparecer o no en la liga (D23). Vuelve a pedir la liga y el estado. */
export function useCambiarPreferenciaLiga() {
  const { api } = useSesion();
  const clienteQuery = useQueryClient();
  return useMutation({
    mutationFn: async (cuerpo: PreferenciaLiga) => api.patch<PreferenciaLiga>("/v1/liga/preferencia", cuerpo),
    onSuccess: () => void clienteQuery.invalidateQueries({ queryKey: clavesGamificacion.todo }),
  });
}

/** POST /v1/pausa: deja el estado nuevo en la caché (el marcador de la cabecera celebra la XP). */
export function useRegistrarPausa() {
  const { api, perfil } = useSesion();
  const clienteQuery = useQueryClient();
  const usuarioId = perfil?.id ?? null;
  return useMutation({
    mutationFn: async (pausa: PausaCompletada) => comprobarEstado(await api.post<unknown>("/v1/pausa", pausa)),
    onSuccess: (estado) => {
      clienteQuery.setQueryData(clavesGamificacion.estado(usuarioId), estado);
      void clienteQuery.invalidateQueries({ queryKey: clavesGamificacion.liga(usuarioId) });
    },
  });
}

/** Para los juegos y la sesión: al terminar algo, vuelve a pedir el estado y el marcador celebra lo nuevo. */
export function useRefrescarGamificacion(): () => void {
  const clienteQuery = useQueryClient();
  return useCallback(() => void clienteQuery.invalidateQueries({ queryKey: clavesGamificacion.todo }), [clienteQuery]);
}

/** GET /v1/gamificacion/encuesta: si toca mostrar la encuesta de satisfacción laboral (voluntaria). */
export function useEncuesta() {
  const { api, perfil } = useSesion();
  const usuarioId = perfil?.id ?? null;
  return useQuery({
    queryKey: [...clavesGamificacion.todo, "encuesta", usuarioId],
    queryFn: async () => api.get<EstadoEncuesta>("/v1/gamificacion/encuesta"),
    enabled: usuarioId !== null && perfil?.rol === "usuario",
    staleTime: 60_000,
    retry: reintentarSiSePuede,
  });
}

/** POST /v1/gamificacion/encuesta: respuesta o «ahora no». */
export function useResponderEncuesta() {
  const { api, perfil } = useSesion();
  const clienteQuery = useQueryClient();
  const usuarioId = perfil?.id ?? null;
  return useMutation({
    mutationFn: async (cuerpo: RespuestaEncuesta) => api.post<EstadoEncuesta>("/v1/gamificacion/encuesta", cuerpo),
    onSuccess: (estado) => clienteQuery.setQueryData([...clavesGamificacion.todo, "encuesta", usuarioId], estado),
  });
}

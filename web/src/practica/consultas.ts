// Consultas y mutaciones del flujo de práctica con React Query (rutas del sprint 1, contratos/README.md).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";
import { ErrorApi } from "../lib/api";
import type { EstadoJuego, Yo } from "../lib/tipos";
import { CLAVE_YO, useSesion } from "../sesion/sesion";
import type { Autoevaluacion, NuevaRespuesta } from "./tipos";
import { comprobarCaso, comprobarEstadoJuego, comprobarRespuestaCreada } from "./validar";

/** Las claves llevan el id de la persona para que dos cuentas en el mismo navegador no compartan caché. */
export const clavesPractica = {
  juego: (usuarioId: string | null) => ["practica", "juego", usuarioId] as const,
  caso: (usuarioId: string | null) => ["practica", "caso-siguiente", usuarioId] as const,
};

/** Igual que GET /v1/yo: reintenta dos veces solo lo que la API marca como reintentable. */
function reintentarSiSePuede(intentos: number, error: unknown): boolean {
  return error instanceof ErrorApi && error.reintentable && intentos < 2;
}

/** GET /v1/juego. Mientras llega, muestra el juego que ya trajo GET /v1/yo. */
export function useJuego() {
  const { api, perfil, juego } = useSesion();
  const usuarioId = perfil?.id ?? null;
  return useQuery({
    queryKey: clavesPractica.juego(usuarioId),
    queryFn: async () => comprobarEstadoJuego(await api.get<unknown>("/v1/juego")),
    enabled: usuarioId !== null,
    placeholderData: juego ?? undefined,
    staleTime: 30_000,
    retry: reintentarSiSePuede,
  });
}

/** GET /v1/casos/siguiente. No cambia solo: se vuelve a pedir al terminar un reto (useRefrescarPractica). */
export function useCasoSiguiente() {
  const { api, perfil } = useSesion();
  const usuarioId = perfil?.id ?? null;
  return useQuery({
    queryKey: clavesPractica.caso(usuarioId),
    queryFn: async () => comprobarCaso(await api.get<unknown>("/v1/casos/siguiente")),
    enabled: usuarioId !== null,
    staleTime: Infinity,
    retry: reintentarSiSePuede,
  });
}

/** POST /v1/respuestas: devuelve la respuesta modelo y la rúbrica. */
export function useEnviarRespuesta() {
  const { api } = useSesion();
  return useMutation({
    mutationFn: async (nueva: NuevaRespuesta) => comprobarRespuestaCreada(await api.post<unknown>("/v1/respuestas", nueva)),
  });
}

/** POST /v1/respuestas/{id}/autoevaluacion: devuelve el EstadoJuego nuevo y lo deja en la caché de juego y de yo. */
export function useGuardarAutoevaluacion() {
  const { api, perfil } = useSesion();
  const clienteQuery = useQueryClient();
  const usuarioId = perfil?.id ?? null;
  return useMutation({
    mutationFn: async ({ respuestaId, autoevaluacion }: { respuestaId: string; autoevaluacion: Autoevaluacion }) =>
      comprobarEstadoJuego(
        await api.post<unknown>(`/v1/respuestas/${encodeURIComponent(respuestaId)}/autoevaluacion`, autoevaluacion),
      ),
    onSuccess: (estado: EstadoJuego) => {
      clienteQuery.setQueryData(clavesPractica.juego(usuarioId), estado);
      clienteQuery.setQueriesData<Yo>({ queryKey: [CLAVE_YO] }, (yo) => (yo ? { ...yo, juego: estado } : yo));
    },
  });
}

/** Al volver al inicio: vuelve a pedir el juego, el yo y el siguiente caso (este último desde cero, sin el caso ya resuelto). */
export function useRefrescarPractica(): () => void {
  const { perfil } = useSesion();
  const clienteQuery = useQueryClient();
  const usuarioId = perfil?.id ?? null;
  return useCallback(() => {
    void clienteQuery.invalidateQueries({ queryKey: clavesPractica.juego(usuarioId) });
    void clienteQuery.resetQueries({ queryKey: clavesPractica.caso(usuarioId) });
    void clienteQuery.invalidateQueries({ queryKey: [CLAVE_YO] });
  }, [clienteQuery, usuarioId]);
}

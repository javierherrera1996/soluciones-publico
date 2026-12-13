// Consultas y mutaciones de los juegos rápidos con React Query (rutas en contratos/README.md y SPEC §16).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ErrorApi } from "../lib/api";
import { clavesPractica } from "../practica/consultas";
import { CLAVE_YO, useSesion } from "../sesion/sesion";
import { conHabilidad } from "./logica";
import type { JuegoConContenido, Leccion, Pregunta, ResultadoLeccion, ResultadoPregunta } from "./tipos";
import {
  comprobarPregunta,
  comprobarResultadoLeccion,
  comprobarResultadoPregunta,
} from "./validar";

/** Las claves llevan el id de la persona para que dos cuentas en el mismo navegador no compartan caché. */
export const clavesJuegos = {
  item: (juego: JuegoConContenido, usuarioId: string | null, habilidad: string | null, ronda: number) =>
    ["juegos", juego, "siguiente", usuarioId, habilidad, ronda] as const,
  pregunta: (usuarioId: string | null, habilidad: string | null, leccion: number, numero: number) =>
    ["juegos", "pregunta_manual", "siguiente", usuarioId, habilidad, leccion, numero] as const,
};

/** Igual que GET /v1/yo: reintenta dos veces solo lo que la API marca como reintentable. */
function reintentarSiSePuede(intentos: number, error: unknown): boolean {
  return error instanceof ErrorApi && error.reintentable && intentos < 2;
}

/** true si la API dijo que no hay casos o preguntas por hoy. */
export function esNoEncontrado(error: unknown): error is ErrorApi {
  return error instanceof ErrorApi && error.codigo === "NO_ENCONTRADO";
}

/**
 * GET /v1/juegos/{juego}/siguiente. Cada `ronda` es un caso nuevo («Jugar otra vez»). No se guarda en caché al salir
 * (gcTime 0): al volver a entrar se pide otro.
 */
export function useItemJuego<T>(
  juego: JuegoConContenido,
  habilidad: string | null,
  ronda: number,
  comprobar: (datos: unknown) => T,
) {
  const { api, perfil } = useSesion();
  const usuarioId = perfil?.id ?? null;
  return useQuery({
    queryKey: clavesJuegos.item(juego, usuarioId, habilidad, ronda),
    queryFn: async () => comprobar(await api.get<unknown>(conHabilidad(`/v1/juegos/${juego}/siguiente`, habilidad))),
    enabled: usuarioId !== null,
    staleTime: Infinity,
    gcTime: 0,
    retry: reintentarSiSePuede,
  });
}

/** Al terminar un juego cambian la XP y la racha: se vuelven a pedir el juego y el yo. */
function useRefrescarProgreso() {
  const { perfil } = useSesion();
  const clienteQuery = useQueryClient();
  return () => {
    void clienteQuery.invalidateQueries({ queryKey: clavesPractica.juego(perfil?.id ?? null) });
    void clienteQuery.invalidateQueries({ queryKey: [CLAVE_YO] });
  };
}

/** POST /v1/juegos/{juego}/{item_id}/respuesta: devuelve el resultado calificado. */
export function useResponderJuego<C, R>(juego: JuegoConContenido, comprobar: (datos: unknown) => R) {
  const { api } = useSesion();
  const refrescar = useRefrescarProgreso();
  return useMutation({
    mutationFn: async ({ itemId, cuerpo }: { itemId: string; cuerpo: C }) =>
      comprobar(await api.post<unknown>(`/v1/juegos/${juego}/${encodeURIComponent(itemId)}/respuesta`, cuerpo)),
    onSuccess: refrescar,
  });
}

/** GET /v1/preguntas/siguiente para la pregunta `numero` de la lección `leccion`. */
export function usePreguntaSiguiente(habilidad: string | null, leccion: number, numero: number, activa: boolean) {
  const { api, perfil } = useSesion();
  const usuarioId = perfil?.id ?? null;
  return useQuery<Pregunta>({
    queryKey: clavesJuegos.pregunta(usuarioId, habilidad, leccion, numero),
    queryFn: async () => comprobarPregunta(await api.get<unknown>(conHabilidad("/v1/preguntas/siguiente", habilidad))),
    enabled: usuarioId !== null && activa,
    staleTime: Infinity,
    gcTime: 0,
    retry: reintentarSiSePuede,
  });
}

/** POST /v1/preguntas/{id}/respuesta con {"elegida": n}. */
export function useResponderPregunta() {
  const { api } = useSesion();
  return useMutation({
    mutationFn: async ({ preguntaId, elegida }: { preguntaId: string; elegida: number }): Promise<ResultadoPregunta> =>
      comprobarResultadoPregunta(
        await api.post<unknown>(`/v1/preguntas/${encodeURIComponent(preguntaId)}/respuesta`, { elegida }),
      ),
  });
}

/** POST /v1/juegos/pregunta_manual/leccion: cierra la lección (deja el evento juego_completado). */
export function useCerrarLeccion() {
  const { api } = useSesion();
  const refrescar = useRefrescarProgreso();
  return useMutation({
    mutationFn: async (leccion: Leccion): Promise<ResultadoLeccion> =>
      comprobarResultadoLeccion(await api.post<unknown>("/v1/juegos/pregunta_manual/leccion", leccion)),
    onSuccess: refrescar,
  });
}

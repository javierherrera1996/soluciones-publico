// GET /v1/sesion/hoy, GET /v1/yo/dominio y POST /v1/practica/inicio, con React Query.
import { useQuery } from "@tanstack/react-query";
import { ErrorApi } from "../../lib/api";
import { useSesion } from "../sesion";
import { comprobarDominioDimensiones, comprobarSesionHoy } from "./tipos";

export const clavesSesionHoy = {
  hoy: (usuarioId: string | null) => ["sesion-hoy", usuarioId] as const,
  dominio: (usuarioId: string | null) => ["dominio-dimensiones", usuarioId] as const,
};

function reintentarSiSePuede(intentos: number, error: unknown): boolean {
  return error instanceof ErrorApi && error.reintentable && intentos < 2;
}

/** El plan de hoy. Se vuelve a pedir al montar (al volver de un juego trae lo hecho). */
export function useSesionHoy() {
  const { api, perfil } = useSesion();
  const usuarioId = perfil?.id ?? null;
  return useQuery({
    queryKey: clavesSesionHoy.hoy(usuarioId),
    queryFn: async () => comprobarSesionHoy(await api.get<unknown>("/v1/sesion/hoy")),
    enabled: usuarioId !== null,
    refetchOnMount: "always",
    retry: reintentarSiSePuede,
  });
}

/** Las tres dimensiones con sus habilidades. */
export function useDominioDimensiones() {
  const { api, perfil } = useSesion();
  const usuarioId = perfil?.id ?? null;
  return useQuery({
    queryKey: clavesSesionHoy.dominio(usuarioId),
    queryFn: async () => comprobarDominioDimensiones(await api.get<unknown>("/v1/yo/dominio")),
    enabled: usuarioId !== null,
    refetchOnMount: "always",
    retry: reintentarSiSePuede,
  });
}

export type OrigenPractica = "popup_random" | "boton_normal";

/** Avisa que la persona empezó a practicar (D17). Si la ruta no existe todavía (404) o falla, no importa: se sigue. */
export async function avisarInicio(api: ReturnType<typeof useSesion>["api"], origen: OrigenPractica): Promise<void> {
  try {
    await api.post<unknown>("/v1/practica/inicio", { origen });
  } catch {
    // Nunca frena la práctica.
  }
}

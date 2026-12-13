// Consultas y mutaciones de los juegos con IA (contratos/README.md, «Juegos con IA»).
import { useMutation, useQuery } from "@tanstack/react-query";
import { useSesion } from "../sesion/sesion";
import { consulta } from "./textos";
import type {
  ConversacionInicio,
  ConversacionRespuesta,
  ConversacionResultado,
  FraseTraducelo,
  Momento,
  RespuestaTraducelo,
  TraduceloResultado,
} from "./tipos";

function exigir<T>(valor: unknown, campos: string[]): T {
  const objeto = valor as Record<string, unknown> | null;
  if (typeof objeto !== "object" || objeto === null || campos.some((c) => !(c in objeto))) {
    throw new Error("La respuesta del servidor no tiene el formato esperado. Intenta de nuevo.");
  }
  return valor as T;
}

/** POST /v1/conversaciones. Va en una consulta (no en un efecto) para abrir una sola conversación por visita. */
export function useAbrirConversacion(habilidad: string | null, momento: Momento | null, intento: number) {
  const { api, perfil } = useSesion();
  return useQuery({
    queryKey: ["conversacion", "abrir", perfil?.id ?? null, habilidad, momento, intento],
    queryFn: async () =>
      exigir<ConversacionInicio>(await api.post<unknown>(`/v1/conversaciones${consulta(habilidad, momento)}`), [
        "id",
        "caso",
        "turnos",
        "animo",
      ]),
    enabled: perfil !== null,
    staleTime: Infinity,
    gcTime: 0,
    retry: false,
    refetchOnWindowFocus: false,
  });
}

/** POST /v1/conversaciones/{id}/turnos */
export function useEnviarTurno(conversacionId: string) {
  const { api } = useSesion();
  return useMutation({
    mutationFn: async (texto: string) =>
      exigir<ConversacionRespuesta>(
        await api.post<unknown>(`/v1/conversaciones/${encodeURIComponent(conversacionId)}/turnos`, { texto }),
        ["turno_servidor", "turno_ciudadano", "animo", "fin", "turnos_restantes"],
      ),
  });
}

/** POST /v1/conversaciones/{id}/calificar */
export function useCalificarConversacion(conversacionId: string) {
  const { api } = useSesion();
  return useMutation({
    mutationFn: async () =>
      exigir<ConversacionResultado>(
        await api.post<unknown>(`/v1/conversaciones/${encodeURIComponent(conversacionId)}/calificar`),
        ["criterios", "comentario", "aciertos", "total"],
      ),
  });
}

/** GET /v1/traducelo/siguiente */
export function useFraseTraducelo(habilidad: string | null, momento: Momento | null, intento: number) {
  const { api, perfil } = useSesion();
  return useQuery({
    queryKey: ["traducelo", "siguiente", perfil?.id ?? null, habilidad, momento, intento],
    queryFn: async () =>
      exigir<FraseTraducelo>(await api.get<unknown>(`/v1/traducelo/siguiente${consulta(habilidad, momento)}`), [
        "id",
        "frase_funcionario",
        "tiempo_s",
      ]),
    enabled: perfil !== null,
    staleTime: Infinity,
    gcTime: 0,
    retry: false,
    refetchOnWindowFocus: false,
  });
}

/** POST /v1/traducelo/{frase_id}/respuesta */
export function useResponderTraducelo(fraseId: string) {
  const { api } = useSesion();
  return useMutation({
    mutationFn: async (respuesta: RespuestaTraducelo) =>
      exigir<TraduceloResultado>(
        await api.post<unknown>(`/v1/traducelo/${encodeURIComponent(fraseId)}/respuesta`, respuesta),
        ["criterios", "version_clara", "fuera_de_tiempo"],
      ),
  });
}

// Juegos de confianza y pop-up aleatorio con React Query (contratos/README.md, «Juegos de confianza»).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ErrorApi, MENSAJE_INESPERADO } from "../lib/api";
import { useSesion } from "../sesion/sesion";
import type { DecisionGuardada, EntradaDecision, EstadoConfianza, Popup, ResultadosConfianza } from "./tipos";

/** Las claves llevan el id de la persona para que dos cuentas en el mismo navegador no compartan caché. */
export const clavesConfianza = {
  todo: ["confianza"] as const,
  estado: (id: string | null) => ["confianza", "estado", id] as const,
  resultados: (id: string | null) => ["confianza", "resultados", id] as const,
  popup: (id: string | null) => ["confianza", "popup", id] as const,
};

const inesperado = () => new ErrorApi("INESPERADO", MENSAJE_INESPERADO, true, 200);
const reintentar = (intentos: number, error: Error) => error instanceof ErrorApi && error.reintentable && intentos < 2;
const esObjeto = (d: unknown): d is Record<string, unknown> => typeof d === "object" && d !== null;

function comprobarEstado(d: unknown): EstadoConfianza {
  if (!esObjeto(d) || !esObjeto(d.consentimiento) || !Array.isArray(d.rondas) || !Array.isArray(d.pendientes)) {
    throw inesperado();
  }
  return d as EstadoConfianza;
}

function comprobarResultados(d: unknown): ResultadosConfianza {
  if (!esObjeto(d) || !Array.isArray(d.resultados) || !Array.isArray(d.pendientes)) throw inesperado();
  return d as ResultadosConfianza;
}

function comprobarGuardada(d: unknown): DecisionGuardada {
  if (!esObjeto(d) || typeof d.juego !== "string" || typeof d.resultado_desde !== "string") throw inesperado();
  return d as DecisionGuardada;
}

/** GET /v1/confianza/estado: consentimiento, rondas y juegos. */
export function useEstadoConfianza() {
  const { api, perfil } = useSesion();
  const id = perfil?.id ?? null;
  return useQuery({
    queryKey: clavesConfianza.estado(id),
    queryFn: async () => comprobarEstado(await api.get<unknown>("/v1/confianza/estado")),
    enabled: id !== null,
    retry: reintentar,
  });
}

/** GET /v1/confianza/resultados: fichas por juego y lo que espera emparejarse. */
export function useResultadosConfianza() {
  const { api, perfil } = useSesion();
  const id = perfil?.id ?? null;
  return useQuery({
    queryKey: clavesConfianza.resultados(id),
    queryFn: async () => comprobarResultados(await api.get<unknown>("/v1/confianza/resultados")),
    enabled: id !== null,
    retry: reintentar,
  });
}

/** POST /v1/confianza/consentimiento con la versión que se leyó. Deja el estado nuevo en la caché. */
export function useAceptarConsentimiento() {
  const { api, perfil } = useSesion();
  const clienteQuery = useQueryClient();
  return useMutation({
    mutationFn: async (version: string) =>
      comprobarEstado(await api.post<unknown>("/v1/confianza/consentimiento", { version })),
    onSuccess: (estado) => clienteQuery.setQueryData(clavesConfianza.estado(perfil?.id ?? null), estado),
  });
}

/** POST /v1/confianza/decisiones. Al terminar, vuelve a pedir el estado y los resultados. */
export function useGuardarDecision() {
  const { api } = useSesion();
  const clienteQuery = useQueryClient();
  return useMutation({
    mutationFn: async (entrada: EntradaDecision) =>
      comprobarGuardada(await api.post<unknown>("/v1/confianza/decisiones", entrada)),
    onSuccess: () => void clienteQuery.invalidateQueries({ queryKey: clavesConfianza.todo }),
  });
}

/**
 * GET /v1/confianza/popup: si hoy toca la invitación a practicar (D17). La primera vez, la API sortea.
 * Cualquier respuesta rara o error cuenta como «no mostrar»: la invitación nunca estorba.
 */
export function usePopup(activo: boolean) {
  const { api, perfil } = useSesion();
  const id = perfil?.id ?? null;
  return useQuery({
    queryKey: clavesConfianza.popup(id),
    queryFn: async (): Promise<Popup> => {
      const d = await api.get<unknown>("/v1/confianza/popup");
      return { mostrar: esObjeto(d) && d.mostrar === true };
    },
    enabled: activo && id !== null,
    staleTime: Infinity,
    retry: false,
    refetchOnWindowFocus: false,
  });
}

/** POST /v1/confianza/popup/visto: la invitación se mostró (exposición); no vuelve a salir hoy. Si falla, no pasa nada. */
export function useMarcarPopupVisto() {
  const { api } = useSesion();
  return useMutation({ mutationFn: () => api.post<unknown>("/v1/confianza/popup/visto") });
}

/** POST /v1/confianza/popup/respuesta: «Sí, vamos» (true) o «Ahora no» (false). Si falla, no pasa nada. */
export function useResponderPopup() {
  const { api } = useSesion();
  return useMutation({ mutationFn: (acepto: boolean) => api.post<unknown>("/v1/confianza/popup/respuesta", { acepto }) });
}

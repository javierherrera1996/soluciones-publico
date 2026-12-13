// GET /v1/admin/uso-ia/hoy (rol admin): gasto en IA de hoy frente al tope diario, por tarea.
// Contrato: contratos/schemas/uso_ia_hoy.schema.json. Solo agregados, sin datos de personas.
import { useQuery } from "@tanstack/react-query";
import { ErrorApi, MENSAJE_INESPERADO } from "../../lib/api";
import { useSesion } from "../../sesion/sesion";

export type TareaUsoIa = { tarea: string; llamadas: number; gasto_usd: number };

export type UsoIaHoy = {
  /** Día de hoy en Bogotá, AAAA-MM-DD. */
  fecha: string;
  gasto_usd: number;
  tope_usd: number;
  llamadas: number;
  /** De mayor a menor gasto. */
  por_tarea: TareaUsoIa[];
};

export const RUTA_USO_IA_HOY = "/v1/admin/uso-ia/hoy";

export const clavesUsoIa = {
  hoy: (usuarioId: string | null) => ["admin", "uso-ia", "hoy", usuarioId] as const,
};

export function comprobarUsoIa(datos: unknown): UsoIaHoy {
  const u = datos as Partial<UsoIaHoy> | null;
  if (!u || typeof u.gasto_usd !== "number" || typeof u.tope_usd !== "number" || !Array.isArray(u.por_tarea)) {
    throw new ErrorApi("INESPERADO", MENSAJE_INESPERADO, false, 200);
  }
  return u as UsoIaHoy;
}

/** El uso de hoy; se refresca cada minuto mientras el panel está abierto. */
export function useUsoIaHoy() {
  const { api, perfil } = useSesion();
  const usuarioId = perfil?.id ?? null;
  return useQuery({
    queryKey: clavesUsoIa.hoy(usuarioId),
    queryFn: async () => comprobarUsoIa(await api.get<unknown>(RUTA_USO_IA_HOY)),
    enabled: usuarioId !== null && perfil?.rol === "admin",
    staleTime: 30_000,
    refetchInterval: 60_000,
  });
}

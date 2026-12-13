// Datos del panel de confianza e impacto: GET /v1/admin/impacto y su CSV (SPEC §8.5).
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { ErrorApi, MENSAJE_INESPERADO, type ClienteApi } from "../lib/api";
import { useSesion } from "../sesion/sesion";
import type { Fuente, PanelImpacto } from "./tipos";

export const CLAVE_IMPACTO = ["admin", "impacto"] as const;

export function rutaImpacto(fuente: Fuente, csv = false): string {
  const base = `/v1/admin/impacto${csv ? "/csv" : ""}`;
  return fuente === "todos" ? base : `${base}?fuente=${fuente}`;
}

function esPanel(datos: unknown): datos is PanelImpacto {
  if (typeof datos !== "object" || datos === null) return false;
  const p = datos as Partial<PanelImpacto>;
  return (
    Array.isArray(p.indices) &&
    Array.isArray(p.comparacion) &&
    Array.isArray(p.distribucion) &&
    Array.isArray(p.estimaciones) &&
    typeof p.gemelos === "object" &&
    p.gemelos !== null &&
    typeof p.personas === "object"
  );
}

const reintentar = (intentos: number, error: Error) => error instanceof ErrorApi && error.reintentable && intentos < 2;

/** El panel completo. Al cambiar de fuente, deja ver el anterior mientras llega el nuevo. */
export function useImpacto(fuente: Fuente) {
  const { api, perfil } = useSesion();
  return useQuery({
    queryKey: [...CLAVE_IMPACTO, perfil?.id ?? null, fuente],
    queryFn: async () => {
      const datos = await api.get<unknown>(rutaImpacto(fuente));
      if (!esPanel(datos)) throw new ErrorApi("INESPERADO", MENSAJE_INESPERADO, true, 200);
      return datos;
    },
    enabled: Boolean(perfil),
    placeholderData: keepPreviousData,
    retry: reintentar,
  });
}

export const NOMBRE_CSV = "impacto_agregados.csv";

/** Baja el CSV de los agregados con la sesión de quien está dentro y lo guarda como archivo. */
export async function descargarCsv(api: ClienteApi, fuente: Fuente): Promise<string> {
  const texto = await api.get<unknown>(rutaImpacto(fuente, true));
  if (typeof texto !== "string" || !texto.trim()) throw new ErrorApi("INESPERADO", MENSAJE_INESPERADO, true, 200);
  const limpio = texto.replace(/^﻿/, "");
  const archivo = new Blob(["﻿", limpio], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(archivo);
  const enlace = document.createElement("a");
  enlace.href = url;
  enlace.download = NOMBRE_CSV;
  document.body.append(enlace);
  enlace.click();
  enlace.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  return limpio;
}

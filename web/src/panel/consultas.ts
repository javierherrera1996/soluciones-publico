// GET /v1/panel/aprendizaje y su CSV (rol admin).
import { keepPreviousData, useMutation, useQuery } from "@tanstack/react-query";
import { ErrorApi, MENSAJE_INESPERADO } from "../lib/api";
import { useSesion } from "../sesion/sesion";
import type { OpcionSinteticos, PanelAprendizaje } from "./tipos";

export const clavesPanel = {
  aprendizaje: (usuarioId: string | null, sinteticos: OpcionSinteticos) => ["panel", "aprendizaje", usuarioId, sinteticos] as const,
};

function comprobarPanel(datos: unknown): PanelAprendizaje {
  const p = datos as Partial<PanelAprendizaje> | null;
  if (!p || !p.uso || !Array.isArray(p.entidades) || !Array.isArray(p.habilidades) || !p.sinteticos) {
    throw new ErrorApi("INESPERADO", MENSAJE_INESPERADO, false, 200);
  }
  return p as PanelAprendizaje;
}

export function usePanelAprendizaje(sinteticos: OpcionSinteticos) {
  const { api, perfil } = useSesion();
  const usuarioId = perfil?.id ?? null;
  return useQuery({
    queryKey: clavesPanel.aprendizaje(usuarioId, sinteticos),
    queryFn: async () => comprobarPanel(await api.get<unknown>(`/v1/panel/aprendizaje?sinteticos=${sinteticos}`)),
    enabled: usuarioId !== null,
    staleTime: 60_000,
    placeholderData: keepPreviousData, // al cambiar el filtro, el panel guarda su forma mientras llega lo nuevo
  });
}

/** Baja el CSV: lo pide con el token de la sesión y lo entrega como archivo (con BOM para que Excel lea las tildes). */
export function useDescargarCsv() {
  const { api } = useSesion();
  return useMutation({
    mutationFn: async (sinteticos: OpcionSinteticos) => {
      const texto = await api.get<unknown>(`/v1/panel/aprendizaje.csv?sinteticos=${sinteticos}`);
      if (typeof texto !== "string") throw new ErrorApi("INESPERADO", MENSAJE_INESPERADO, false, 200);
      const archivo = new Blob([`﻿${texto.replace(/^﻿/, "")}`], { type: "text/csv;charset=utf-8" });
      const url = URL.createObjectURL(archivo);
      const enlace = document.createElement("a");
      enlace.href = url;
      enlace.download = `aprendizaje-${new Date().toISOString().slice(0, 10)}.csv`;
      document.body.append(enlace);
      enlace.click();
      enlace.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      return texto;
    },
  });
}

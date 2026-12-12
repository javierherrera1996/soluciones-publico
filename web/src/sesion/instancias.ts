import { config } from "../config";
import { crearClienteApi } from "../lib/api";
import { supabase } from "../lib/supabase";
import { fuenteSimulada, fuenteSupabase, fuenteVacia, type FuenteSesion } from "./fuentes";

/** Fuente de sesión de la app: simulada en modo mocks, Supabase si está configurado, vacía si no. */
export const fuente: FuenteSesion = config.usarMocks
  ? fuenteSimulada()
  : supabase
    ? fuenteSupabase(supabase, { apiUrl: config.apiUrl })
    : fuenteVacia;

/** Cliente de la API con el token vigente (supabase-js lo renueva solo). */
export const api = crearClienteApi({
  baseUrl: config.apiUrl,
  obtenerToken: async () => (await fuente.leer())?.token ?? null,
});

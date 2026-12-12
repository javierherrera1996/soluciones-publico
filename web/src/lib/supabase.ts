import { createClient, type SupabaseClient } from "@supabase/supabase-js";
import { config } from "../config";

/**
 * Cliente de Supabase Auth (SPEC §14). Es null si faltan VITE_SUPABASE_URL o VITE_SUPABASE_ANON_KEY,
 * y en modo mocks, donde la sesión es simulada.
 */
export const supabase: SupabaseClient | null =
  !config.usarMocks && config.supabaseUrl && config.supabaseAnonKey
    ? createClient(config.supabaseUrl, config.supabaseAnonKey, {
        auth: { flowType: "pkce", persistSession: true, autoRefreshToken: true, detectSessionInUrl: true },
      })
    : null;

export type ProveedorOAuth = "google" | "azure";

export class IngresoNoConfigurado extends Error {
  override readonly name = "IngresoNoConfigurado";
}

/** Abre el ingreso con Google o Microsoft (proveedor `azure`). Supabase vuelve a la raíz de la app con la sesión. */
export async function entrarConProveedor(proveedor: ProveedorOAuth): Promise<void> {
  if (!supabase) {
    throw new IngresoNoConfigurado("Faltan VITE_SUPABASE_URL y VITE_SUPABASE_ANON_KEY.");
  }
  const { error } = await supabase.auth.signInWithOAuth({
    provider: proveedor,
    options: {
      redirectTo: window.location.origin,
      ...(proveedor === "azure" ? { scopes: "email" } : {}),
    },
  });
  if (error) throw error;
}

export const AVISO_REGRESO_FALLIDO = "No pudimos completar el ingreso. Intenta de nuevo.";

// Lo que Supabase agrega a la URL al volver de Google o Microsoft (PKCE: ?code=…&sb_flow_id=…; si falla: ?error=…).
const PARAMETROS_DE_REGRESO = ["code", "sb_flow_id", "error", "error_code", "error_description"];

/**
 * Quita de la URL los parámetros del regreso de OAuth, sin recargar ni tocar el resto de la URL.
 * supabase-js ya borra ?code= cuando el intercambio sale bien; esto cubre cuando falla o trae ?error=.
 * Devuelve true si había alguno.
 */
export function quitarParametrosDeRegreso(ventana: Pick<Window, "location" | "history"> = window): boolean {
  const url = new URL(ventana.location.href);
  const hash = new URLSearchParams(url.hash.slice(1));
  const enBusqueda = PARAMETROS_DE_REGRESO.filter((nombre) => url.searchParams.has(nombre));
  const enHash = PARAMETROS_DE_REGRESO.filter((nombre) => hash.has(nombre));
  if (enBusqueda.length === 0 && enHash.length === 0) return false;

  enBusqueda.forEach((nombre) => url.searchParams.delete(nombre));
  if (enHash.length > 0) {
    enHash.forEach((nombre) => hash.delete(nombre));
    const resto = hash.toString();
    url.hash = resto ? `#${resto}` : "";
  }
  ventana.history.replaceState(ventana.history.state, "", url.toString());
  return true;
}

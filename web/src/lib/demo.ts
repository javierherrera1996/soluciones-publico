import type { SupabaseClient } from "@supabase/supabase-js";
import { crearClienteApi } from "./api";
import type { Rol } from "./tipos";

/** demo_sesion.schema.json: salida de POST /v1/demo/sesion, lista para supabase.auth.setSession. */
export type TokensDemo = { access_token: string; refresh_token: string };

export const MENSAJE_DEMO_NO_DISPONIBLE = "La demo no está disponible ahora. Intenta en un momento.";

/** No se pudo abrir la demo: la API no respondió, respondió con error o fuera del contrato, o Supabase rechazó los tokens. */
export class DemoNoDisponible extends Error {
  override readonly name = "DemoNoDisponible";

  constructor(causa?: unknown) {
    super(MENSAJE_DEMO_NO_DISPONIBLE, { cause: causa });
  }
}

export function esTokensDemo(datos: unknown): datos is TokensDemo {
  if (typeof datos !== "object" || datos === null) return false;
  const { access_token, refresh_token } = datos as Record<string, unknown>;
  return typeof access_token === "string" && access_token.length > 0 && typeof refresh_token === "string" && refresh_token.length > 0;
}

export type OpcionesDemo = {
  /** URL base de la API (VITE_API_URL). */
  apiUrl: string;
  /** Para pruebas. Por defecto, el fetch global. */
  fetch?: typeof fetch;
};

/**
 * Pide a la API los tokens de la cuenta demo (SPEC §14, «Cuentas demo»). La API abre la sesión con DEMO_CLAVE;
 * la clave nunca llega al navegador. Va sin Authorization: la ruta es pública.
 */
export async function pedirTokensDemo(rol: Rol, { apiUrl, fetch }: OpcionesDemo): Promise<TokensDemo> {
  const api = crearClienteApi({ baseUrl: apiUrl, obtenerToken: async () => null, fetch });
  let datos: unknown;
  try {
    datos = await api.post<unknown>("/v1/demo/sesion", { rol });
  } catch (e) {
    throw new DemoNoDisponible(e);
  }
  // Si VITE_API_URL apunta mal, Vercel puede responder 200 con el index.html del front.
  if (!esTokensDemo(datos)) throw new DemoNoDisponible(new Error("La respuesta no cumple demo_sesion.schema.json."));
  return { access_token: datos.access_token, refresh_token: datos.refresh_token };
}

/** Carga los tokens en supabase-js. Desde ahí la sesión se guarda, se renueva sola y avisa a onAuthStateChange. */
export async function abrirSesionDemo(auth: Pick<SupabaseClient["auth"], "setSession">, tokens: TokensDemo): Promise<void> {
  let respuesta: Awaited<ReturnType<typeof auth.setSession>>;
  try {
    respuesta = await auth.setSession(tokens);
  } catch (e) {
    throw new DemoNoDisponible(e);
  }
  if (respuesta.error || !respuesta.data.session) throw new DemoNoDisponible(respuesta.error);
}

/** «Probar como usuario» y «Probar como admin» con Supabase: POST /v1/demo/sesion y luego setSession. */
export async function entrarDemo(auth: Pick<SupabaseClient["auth"], "setSession">, rol: Rol, opciones: OpcionesDemo): Promise<void> {
  await abrirSesionDemo(auth, await pedirTokensDemo(rol, opciones));
}

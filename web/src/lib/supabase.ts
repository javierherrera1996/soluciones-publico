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

// Ingreso con correo y contraseña ------------------------------------------------------------------------------

/** Por qué falló el ingreso o el registro con correo. Cada motivo tiene su mensaje en MENSAJES_CORREO. */
export type MotivoCorreo =
  | "credenciales"
  | "sin_confirmar"
  | "ya_registrado"
  | "clave_debil"
  | "limite"
  | "red"
  | "no_configurado"
  | "otro";

export const MENSAJES_CORREO: Record<MotivoCorreo, string> = {
  credenciales: "El correo o la contraseña no coinciden. Revísalos e intenta de nuevo.",
  sin_confirmar: "Todavía no has confirmado tu correo. Abre el mensaje que te enviamos y vuelve a entrar.",
  ya_registrado: "Ya existe una cuenta con ese correo: entra en la pestaña Entrar.",
  clave_debil: "Esa contraseña es muy fácil de adivinar. Usa al menos 8 caracteres y mezcla letras y números.",
  limite: "Demasiados intentos; espera unos minutos.",
  red: "No pudimos conectarnos. Revisa tu internet e intenta de nuevo.",
  no_configurado: "El ingreso todavía no está configurado en esta versión. Prueba la demo o vuelve más tarde.",
  otro: "No pudimos completar el ingreso. Intenta de nuevo.",
};

/** Error del ingreso con correo, con su motivo ya traducido a un mensaje en español. */
export class ErrorCorreo extends Error {
  override readonly name = "ErrorCorreo";
  constructor(readonly motivo: MotivoCorreo) {
    super(MENSAJES_CORREO[motivo]);
  }
}

/** Traduce un error de supabase-js (AuthError: `code`, `status`, `message`) o de red a un motivo. */
export function motivoDeError(e: unknown): MotivoCorreo {
  if (e instanceof ErrorCorreo) return e.motivo;
  if (e instanceof IngresoNoConfigurado) return "no_configurado";
  const { code, status, name, message } = (e ?? {}) as { code?: string; status?: number; name?: string; message?: string };
  const texto = String(message ?? "");
  if (code === "invalid_credentials" || /invalid login credentials/i.test(texto)) return "credenciales";
  if (code === "email_not_confirmed" || /email not confirmed/i.test(texto)) return "sin_confirmar";
  if (code === "user_already_exists" || code === "email_exists" || /already (registered|exists)/i.test(texto)) return "ya_registrado";
  if (code === "weak_password" || name === "AuthWeakPasswordError" || /password should/i.test(texto)) return "clave_debil";
  if (status === 429 || code?.startsWith("over_") || /rate limit/i.test(texto)) return "limite";
  if (name === "AuthRetryableFetchError" || e instanceof TypeError || /failed to fetch|network/i.test(texto)) return "red";
  return "otro";
}

/** Lo que el ingreso con correo usa de supabase-js. */
type AuthCorreo = Pick<SupabaseClient["auth"], "signInWithPassword" | "signUp">;

/** «Entrar»: correo y contraseña. Si sale bien, onAuthStateChange avisa y las guardas siguen. Lanza ErrorCorreo. */
export async function entrarConCorreo(auth: AuthCorreo, correo: string, clave: string): Promise<void> {
  try {
    const { error } = await auth.signInWithPassword({ email: correo.trim(), password: clave });
    if (error) throw error;
  } catch (e) {
    throw new ErrorCorreo(motivoDeError(e));
  }
}

/**
 * «Crear cuenta». Con la confirmación por correo apagada, Supabase devuelve sesión y la persona entra de una vez
 * (el registro de la bienvenida pide nombre, entidad y autorización). Con la confirmación prendida no hay sesión:
 * el correo trae un enlace que vuelve al origen actual. Si el correo ya tenía cuenta y la confirmación está prendida,
 * Supabase no da error (para no revelar quién tiene cuenta) sino un usuario sin identidades. Lanza ErrorCorreo.
 */
export async function crearCuentaConCorreo(auth: AuthCorreo, correo: string, clave: string): Promise<{ conSesion: boolean }> {
  try {
    const { data, error } = await auth.signUp({
      email: correo.trim(),
      password: clave,
      options: { emailRedirectTo: window.location.origin },
    });
    if (error) throw error;
    if (data.user && Array.isArray(data.user.identities) && data.user.identities.length === 0) {
      throw new ErrorCorreo("ya_registrado");
    }
    return { conSesion: Boolean(data.session) };
  } catch (e) {
    throw new ErrorCorreo(motivoDeError(e));
  }
}

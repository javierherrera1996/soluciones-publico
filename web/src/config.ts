/** Configuración del front. Todo entra por import.meta.env (SPEC §3); nunca hay claves en el código. */
const env = import.meta.env;

export const config = {
  /** URL de la API sin barra final. Vacía = mismo origen. */
  apiUrl: (env.VITE_API_URL ?? "").replace(/\/+$/, ""),
  supabaseUrl: env.VITE_SUPABASE_URL ?? "",
  supabaseAnonKey: env.VITE_SUPABASE_ANON_KEY ?? "",
  /** Con true, MSW responde con contratos/ejemplos/ y la sesión es simulada (sin Supabase). */
  usarMocks: env.VITE_USE_MOCKS === "true",
  /** El proveedor azure de Supabase todavía no está activo: el botón de Microsoft sale solo con true. */
  ingresoMicrosoft: env.VITE_INGRESO_MICROSOFT === "true",
};

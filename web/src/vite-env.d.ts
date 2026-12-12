/// <reference types="vite/client" />

// Variables públicas del front (SPEC §3). Ninguna es secreta: quedan en el navegador.
interface ImportMetaEnv {
  readonly VITE_API_URL?: string;
  readonly VITE_SUPABASE_URL?: string;
  readonly VITE_SUPABASE_ANON_KEY?: string;
  readonly VITE_USE_MOCKS?: string;
  readonly VITE_INGRESO_MICROSOFT?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}

import type { Perfil, Rol } from "../lib/tipos";

export type Enlace = { ruta: string; etiqueta: string };

/** Navegación de cada rol (SPEC §15). La primera ruta es a donde llega después de entrar. */
export const NAVEGACION: Record<Rol, readonly Enlace[]> = {
  usuario: [
    { ruta: "/inicio", etiqueta: "Inicio" },
    { ruta: "/liga", etiqueta: "Liga" },
    { ruta: "/perfil", etiqueta: "Perfil" },
  ],
  admin: [
    { ruta: "/panel", etiqueta: "Panel" },
    { ruta: "/usuarios", etiqueta: "Usuarios" },
    { ruta: "/casos", etiqueta: "Casos" },
  ],
};

export const RUTA_INGRESO = "/ingresar";

/** A dónde va cada quien (SPEC §14, paso 7): sin perfil → /ingresar, usuario → /inicio, admin → /panel. */
export function rutaInicial(perfil: Pick<Perfil, "rol"> | null): string {
  if (!perfil) return RUTA_INGRESO;
  return NAVEGACION[perfil.rol][0].ruta;
}

/**
 * Guarda por rol: null si `perfil` puede ver una ruta de `permitido`; si no, a dónde mandarlo.
 * Un usuario que abre /panel vuelve a /inicio y un admin que abre /inicio vuelve a /panel.
 */
export function destinoGuarda(perfil: Pick<Perfil, "rol"> | null, permitido: Rol): string | null {
  if (!perfil) return RUTA_INGRESO;
  return perfil.rol === permitido ? null : rutaInicial(perfil);
}

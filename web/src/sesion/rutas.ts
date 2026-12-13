import type { Perfil, Rol } from "../lib/tipos";

/**
 * Un destino del menú. `incluye`: rutas que pertenecen a ese grupo y lo dejan resaltado (Practicar agrupa los
 * juegos de confianza y la pausa; Progreso agrupa las credenciales y la liga). `destino`: a dónde lleva el enlace
 * si no es `ruta` (Hoy abre el resumen de la sesión en vez de arrancar el juego).
 */
export type Enlace = { ruta: string; etiqueta: string; incluye?: readonly string[]; destino?: string };

/**
 * Navegación de cada rol (SPEC §15). La primera ruta es a donde llega después de entrar: el usuario llega a la
 * sesión de hoy (/sesion, SPEC §8.6), su puerta de entrada. El usuario tiene 5 destinos (SPEC §15.5): Hoy,
 * Practicar, Progreso, Pregúntale y Perfil; /inicio, /liga, /credenciales y /confianza siguen abiertas dentro de su grupo.
 */
export const NAVEGACION: Record<Rol, readonly Enlace[]> = {
  usuario: [
    { ruta: "/sesion", etiqueta: "Hoy", destino: "/sesion?vista=resumen" },
    { ruta: "/jugar", etiqueta: "Practicar", incluye: ["/confianza", "/pausa", "/inicio"] },
    { ruta: "/progreso", etiqueta: "Progreso", incluye: ["/credenciales", "/liga"] },
    { ruta: "/chat", etiqueta: "Pregúntale" },
    { ruta: "/perfil", etiqueta: "Perfil" },
  ],
  admin: [
    { ruta: "/panel", etiqueta: "Panel" },
    { ruta: "/usuarios", etiqueta: "Usuarios" },
    { ruta: "/casos", etiqueta: "Casos" },
  ],
};

export const RUTA_INGRESO = "/ingresar";

/** A dónde va cada quien (SPEC §14, paso 7): sin perfil → /ingresar, usuario → /sesion, admin → /panel. */
export function rutaInicial(perfil: Pick<Perfil, "rol"> | null): string {
  if (!perfil) return RUTA_INGRESO;
  return NAVEGACION[perfil.rol][0].ruta;
}

/**
 * Guarda por rol: null si `perfil` puede ver una ruta de `permitido`; si no, a dónde mandarlo.
 * Un usuario que abre /panel vuelve a /sesion y un admin que abre /inicio vuelve a /panel.
 */
export function destinoGuarda(perfil: Pick<Perfil, "rol"> | null, permitido: Rol): string | null {
  if (!perfil) return RUTA_INGRESO;
  return perfil.rol === permitido ? null : rutaInicial(perfil);
}

/** true si `enlace` debe verse activo en esta ubicación. Un juego abierto desde la sesión (`?momento=`) es de Hoy. */
export function enlaceActivo(enlace: Enlace, pathname: string, search = ""): boolean {
  const dentro = (ruta: string) => pathname === ruta || pathname.startsWith(`${ruta}/`);
  const desdeSesion = pathname.startsWith("/jugar/") && new URLSearchParams(search).has("momento");
  if (enlace.ruta === "/sesion") return dentro("/sesion") || desdeSesion;
  if (desdeSesion) return false;
  return dentro(enlace.ruta) || (enlace.incluye ?? []).some(dentro);
}

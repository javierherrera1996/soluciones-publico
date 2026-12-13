/**
 * Tema claro u oscuro. Por defecto sigue al dispositivo (prefers-color-scheme); la persona puede fijar
 * «claro» u «oscuro» y la elección queda en localStorage. El resultado va en <html data-tema="claro|oscuro">
 * y estilos.css cambia las variables de color. index.html aplica lo mismo antes de pintar, para que no parpadee.
 */
export type PreferenciaTema = "sistema" | "claro" | "oscuro";
export type Tema = "claro" | "oscuro";

export const CLAVE_TEMA = "cuidadores-tema";
const CONSULTA_OSCURO = "(prefers-color-scheme: dark)";
const COLOR_BARRA: Record<Tema, string> = { claro: "#011C6B", oscuro: "#0B1530" };

export function leerPreferencia(): PreferenciaTema {
  try {
    const guardada = localStorage.getItem(CLAVE_TEMA);
    if (guardada === "claro" || guardada === "oscuro") return guardada;
  } catch {
    // Sin almacenamiento (modo privado estricto): se sigue al dispositivo.
  }
  return "sistema";
}

function consultaOscuro(): MediaQueryList | null {
  return typeof window !== "undefined" && typeof window.matchMedia === "function" ? window.matchMedia(CONSULTA_OSCURO) : null;
}

export function resolverTema(preferencia: PreferenciaTema): Tema {
  if (preferencia !== "sistema") return preferencia;
  return consultaOscuro()?.matches ? "oscuro" : "claro";
}

export function aplicarTema(preferencia: PreferenciaTema): Tema {
  const tema = resolverTema(preferencia);
  const raiz = document.documentElement;
  raiz.dataset.tema = tema;
  raiz.style.colorScheme = tema === "oscuro" ? "dark" : "light";
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", COLOR_BARRA[tema]);
  return tema;
}

export function guardarPreferencia(preferencia: PreferenciaTema): Tema {
  try {
    if (preferencia === "sistema") localStorage.removeItem(CLAVE_TEMA);
    else localStorage.setItem(CLAVE_TEMA, preferencia);
  } catch {
    // Si no se puede guardar, igual se aplica en esta visita.
  }
  return aplicarTema(preferencia);
}

/** Aplica el tema al arrancar y, mientras la persona siga al dispositivo, lo cambia cuando el dispositivo cambie. */
export function iniciarTema(): void {
  aplicarTema(leerPreferencia());
  consultaOscuro()?.addEventListener("change", () => {
    if (leerPreferencia() === "sistema") aplicarTema("sistema");
  });
}

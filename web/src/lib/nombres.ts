/** Nombre de pila para saludar: «Laura Gómez» → «Laura». Sin nombre, la parte del correo antes de la @. */
export function nombreDePila(nombre: string | null | undefined, correo?: string): string {
  const primero = nombre?.trim().split(/\s+/)[0];
  if (primero) return primero;
  return correo?.split("@")[0] ?? "";
}

/** Partículas que no cuentan como nombre ni apellido: «Juan de la Cruz» se lee como «Juan Cruz». */
const PARTICULAS = new Set(["de", "del", "la", "las", "los", "y", "e", "da", "do", "dos", "van", "von"]);

/**
 * Iniciales para el avatar: primer nombre y primer apellido. El nombre colombiano típico tiene 2 nombres y 2 apellidos.
 * 1 palabra: sus 2 primeras letras («Marta» → «MA»). 2: una de cada una («Laura Gómez» → «LG»).
 * 3: palabra 1 + palabra 2 («Ana Ruiz Pérez» → «AR»). 4 o más: palabra 1 + palabra 3 («Javier Andrés Herrera B.» → «JH»).
 * Sin nombre, la primera letra del correo.
 */
export function iniciales(nombre: string | null | undefined, correo?: string): string {
  const todas = nombre?.trim().split(/\s+/).filter(Boolean) ?? [];
  const sinParticulas = todas.filter((p) => !PARTICULAS.has(p.toLocaleLowerCase("es-CO")));
  const partes = sinParticulas.length > 0 ? sinParticulas : todas;
  const letra = (palabra: string) => Array.from(palabra)[0] ?? "";
  let letras: string;
  if (partes.length === 0) letras = Array.from(correo ?? "")[0] ?? "?";
  else if (partes.length === 1) letras = Array.from(partes[0]).slice(0, 2).join("");
  else if (partes.length <= 3) letras = letra(partes[0]) + letra(partes[1]);
  else letras = letra(partes[0]) + letra(partes[2]);
  return letras.toLocaleUpperCase("es-CO");
}

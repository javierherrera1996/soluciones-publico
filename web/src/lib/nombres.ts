/** Nombre de pila para saludar: «Laura Gómez» → «Laura». Sin nombre, la parte del correo antes de la @. */
export function nombreDePila(nombre: string | null | undefined, correo?: string): string {
  const primero = nombre?.trim().split(/\s+/)[0];
  if (primero) return primero;
  return correo?.split("@")[0] ?? "";
}

/** Iniciales para el avatar: «Laura Gómez» → «LG», «Marta» → «M». Sin nombre, la primera letra del correo. */
export function iniciales(nombre: string | null | undefined, correo?: string): string {
  const partes = nombre?.trim().split(/\s+/).filter(Boolean) ?? [];
  if (partes.length === 0) return (correo?.[0] ?? "?").toLocaleUpperCase("es-CO");
  const letras = partes.length === 1 ? partes[0][0] : partes[0][0] + partes[partes.length - 1][0];
  return letras.toLocaleUpperCase("es-CO");
}

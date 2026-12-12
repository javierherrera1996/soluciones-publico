// Textos de la lista de personas: fechas, racha y conteos, en español de Colombia.

const MS_DIA = 24 * 60 * 60 * 1000;

/** "2026-12-12" → fecha local (sin correr el día por la zona horaria). null si no es una fecha válida. */
export function leerFecha(fecha: string): Date | null {
  const partes = /^(\d{4})-(\d{2})-(\d{2})$/.exec(fecha);
  if (!partes) return null;
  const [anio, mes, dia] = [Number(partes[1]), Number(partes[2]), Number(partes[3])];
  const valor = new Date(anio, mes - 1, dia);
  return valor.getMonth() === mes - 1 ? valor : null;
}

function inicioDelDia(fecha: Date): number {
  return new Date(fecha.getFullYear(), fecha.getMonth(), fecha.getDate()).getTime();
}

/**
 * Última práctica legible: «Nunca», «Hoy», «Ayer», «Hace 3 días» y, desde una semana, la fecha («3 de dic»).
 * Si la fecha es de otro año, lleva el año.
 */
export function textoUltimaPractica(fecha: string | null, hoy: Date = new Date()): string {
  if (!fecha) return "Nunca";
  const valor = leerFecha(fecha);
  if (!valor) return fecha;
  const dias = Math.round((inicioDelDia(hoy) - valor.getTime()) / MS_DIA);
  if (dias <= 0) return "Hoy";
  if (dias === 1) return "Ayer";
  if (dias < 7) return `Hace ${dias} días`;
  const conAnio = valor.getFullYear() !== hoy.getFullYear();
  return new Intl.DateTimeFormat("es-CO", { day: "numeric", month: "short", ...(conAnio && { year: "numeric" }) }).format(valor);
}

/** Racha legible: «12 días», «1 día»; null (un admin no practica) → null para que la vista ponga «—». */
export function textoRacha(racha: number | null): string | null {
  if (racha === null) return null;
  return racha === 1 ? "1 día" : `${racha} días`;
}

/** «1 persona», «3 personas». */
export function plural(cantidad: number, singular: string, varias: string): string {
  return `${cantidad} ${cantidad === 1 ? singular : varias}`;
}

// Textos cortos de los avisos: cuándo llegó cada uno y las horas del recordatorio.

const MESES = ["ene.", "feb.", "mar.", "abr.", "may.", "jun.", "jul.", "ago.", "sept.", "oct.", "nov.", "dic."];
const MINUTO = 60_000;
const HORA = 60 * MINUTO;

/** «ahora», «hace 5 min», «hace 3 h», «ayer» o «12 dic.» (más de dos días). */
export function haceCuanto(creada: string, ahora: Date = new Date()): string {
  const fecha = new Date(creada);
  const diferencia = ahora.getTime() - fecha.getTime();
  if (Number.isNaN(diferencia)) return "";
  if (diferencia < MINUTO) return "ahora";
  if (diferencia < HORA) return `hace ${Math.floor(diferencia / MINUTO)} min`;
  if (diferencia < 24 * HORA) return `hace ${Math.floor(diferencia / HORA)} h`;
  if (diferencia < 48 * HORA) return "ayer";
  return `${fecha.getDate()} ${MESES[fecha.getMonth()]}`;
}

/** Las 24 horas del día, para elegir la del recordatorio (hora de Colombia). */
export const HORAS = Array.from({ length: 24 }, (_, hora) => hora);

/** 0 → «12:00 a. m. (medianoche)», 7 → «7:00 a. m.», 12 → «12:00 p. m. (mediodía)», 19 → «7:00 p. m.». */
export function etiquetaHora(hora: number): string {
  if (hora === 0) return "12:00 a. m. (medianoche)";
  if (hora === 12) return "12:00 p. m. (mediodía)";
  return hora < 12 ? `${hora}:00 a. m.` : `${hora - 12}:00 p. m.`;
}

/** «9+» cuando hay muchas: el globo de la campana es pequeño. */
export function textoGlobo(sinLeer: number): string {
  return sinLeer > 9 ? "9+" : String(sinLeer);
}

/** Solo rutas internas de la app (como el contrato): «/inicio» sí; «//otro.sitio», «/\\x» o «https://…», no. */
export function esRutaInterna(url: string | null | undefined): url is string {
  return typeof url === "string" && /^\/(?![/\\])/.test(url);
}

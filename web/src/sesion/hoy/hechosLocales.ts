// Lo que la persona acaba de terminar (?hecho=<momento> al volver de un juego), para mostrarlo de una vez aunque la
// API todavía no lo vea (el juego registra su evento por su lado). Vive en sessionStorage, por persona y por día.
import { MOMENTOS, type Momento } from "./tipos";

const CLAVE = "cuidadores:sesion-hoy";

type Guardado = { usuario: string; fecha: string; momentos: Momento[] };

export function esMomento(x: unknown): x is Momento {
  return typeof x === "string" && (MOMENTOS as readonly string[]).includes(x);
}

/** «2026-12-12»: el día de hoy en Bogotá, como `fecha` de la sesión. */
export function fechaBogota(ahora: Date = new Date()): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "America/Bogota", year: "numeric", month: "2-digit", day: "2-digit" }).format(ahora);
}

function leer(): Guardado | null {
  try {
    const crudo = sessionStorage.getItem(CLAVE);
    return crudo ? (JSON.parse(crudo) as Guardado) : null;
  } catch {
    return null;
  }
}

export function hechosLocales(usuario: string, fecha: string): Set<Momento> {
  const g = leer();
  if (!g || g.usuario !== usuario || g.fecha !== fecha || !Array.isArray(g.momentos)) return new Set();
  return new Set(g.momentos.filter(esMomento));
}

export function marcarHechoLocal(usuario: string, fecha: string, momento: Momento): void {
  const momentos = hechosLocales(usuario, fecha);
  momentos.add(momento);
  try {
    sessionStorage.setItem(CLAVE, JSON.stringify({ usuario, fecha, momentos: [...momentos] } satisfies Guardado));
  } catch {
    // Sin almacenamiento (modo privado): igual se muestra en esta visita.
  }
}

// Panel de consejos de la primera semana («Tips Panel»): qué consejos hay, cuáles están hechos y si se ve.
// Lo hecho sale del estado real cuando se puede (permiso de notificaciones, app instalada); lo demás se guarda en
// localStorage, por persona, al usar la acción o al visitar la pantalla.

export type IdConsejo = "recordatorio" | "instalar" | "preguntar_ia" | "reel" | "credenciales" | "confianza";

export type Consejo = {
  id: IdConsejo;
  titulo: string;
  detalle: string;
  /** El único botón del consejo. */
  accion: string;
  /** A dónde lleva. Sin ruta, la acción es local (instalar). */
  ruta?: string;
  icono: string;
};

export const CONSEJOS: readonly Consejo[] = [
  { id: "recordatorio", titulo: "Activa el recordatorio diario", detalle: "Un aviso al día para no perder la racha.", accion: "Activar", ruta: "/perfil", icono: "🔔" },
  { id: "instalar", titulo: "Instala ConfiApp en tu celular", detalle: "Ábrela como una app, sin buscarla en el navegador.", accion: "Instalar", icono: "📲" },
  { id: "preguntar_ia", titulo: "Pregúntale a la IA un caso difícil", detalle: "Te responde con pasos y citas del Manual.", accion: "Preguntar", ruta: "/chat", icono: "💬" },
  { id: "reel", titulo: "Mira el reel del día", detalle: "Un video corto antes del calentamiento.", accion: "Ver el reel", ruta: "/jugar/pregunta?momento=calentamiento", icono: "🎬" },
  { id: "credenciales", titulo: "Revisa tus credenciales", detalle: "Mira qué insignias te faltan.", accion: "Ver credenciales", ruta: "/credenciales", icono: "🏅" },
  { id: "confianza", titulo: "Prueba un juego de confianza", detalle: "Decisiones cortas, sin respuestas correctas.", accion: "Jugar", ruta: "/confianza", icono: "🤝" },
];

export const DIAS_PRIMERA_SEMANA = 7;
const CLAVE = "confia:consejos";

export type EstadoConsejos = { inicio: string; hechos: IdConsejo[]; oculto: boolean };

type Entorno = {
  ahora?: Date;
  /** Notification.permission, si el navegador la tiene. */
  permiso?: string | null;
  /** display-mode: standalone (app instalada). */
  instalada?: boolean;
};

function clave(usuario: string) {
  return `${CLAVE}:${usuario}`;
}

function leer(usuario: string): EstadoConsejos | null {
  try {
    const crudo = localStorage.getItem(clave(usuario));
    if (!crudo) return null;
    const g = JSON.parse(crudo) as Partial<EstadoConsejos>;
    if (typeof g.inicio !== "string") return null;
    return { inicio: g.inicio, hechos: Array.isArray(g.hechos) ? g.hechos.filter(esConsejo) : [], oculto: g.oculto === true };
  } catch {
    return null;
  }
}

function guardar(usuario: string, estado: EstadoConsejos) {
  try {
    localStorage.setItem(clave(usuario), JSON.stringify(estado));
  } catch {
    // Sin almacenamiento (modo privado): el panel funciona igual en esta visita.
  }
}

function esConsejo(x: unknown): x is IdConsejo {
  return CONSEJOS.some((c) => c.id === x);
}

/** El estado guardado de la persona; la primera vez, guarda hoy como el inicio de su primera semana. */
export function estadoConsejos(usuario: string, ahora: Date = new Date()): EstadoConsejos {
  const g = leer(usuario);
  if (g) return g;
  const nuevo: EstadoConsejos = { inicio: ahora.toISOString(), hechos: [], oculto: false };
  guardar(usuario, nuevo);
  return nuevo;
}

/** Marca un consejo como hecho (al usar su acción o al visitar su pantalla). */
export function marcarConsejo(usuario: string | null | undefined, id: IdConsejo): void {
  if (!usuario) return;
  const e = estadoConsejos(usuario);
  if (e.hechos.includes(id)) return;
  guardar(usuario, { ...e, hechos: [...e.hechos, id] });
}

export function ocultarConsejos(usuario: string): void {
  guardar(usuario, { ...estadoConsejos(usuario), oculto: true });
}

export function entornoNavegador(): Entorno {
  const permiso = typeof Notification !== "undefined" ? Notification.permission : null;
  const instalada =
    typeof window !== "undefined" && typeof window.matchMedia === "function"
      ? window.matchMedia("(display-mode: standalone)").matches
      : false;
  return { permiso, instalada };
}

/** Los consejos hechos: el estado real manda (permiso concedido, app instalada) y se suma lo guardado. */
export function consejosHechos(estado: EstadoConsejos, entorno: Entorno = {}): Set<IdConsejo> {
  const hechos = new Set<IdConsejo>(estado.hechos);
  if (entorno.permiso === "granted") hechos.add("recordatorio");
  if (entorno.instalada) hechos.add("instalar");
  return hechos;
}

/** Se ve en la primera semana, si la persona no lo ocultó y le falta al menos un consejo. */
export function mostrarConsejos(estado: EstadoConsejos, hechos: Set<IdConsejo>, ahora: Date = new Date()): boolean {
  if (estado.oculto || hechos.size >= CONSEJOS.length) return false;
  const dias = (ahora.getTime() - new Date(estado.inicio).getTime()) / 86_400_000;
  return dias >= 0 && dias < DIAS_PRIMERA_SEMANA;
}

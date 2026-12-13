// Bienvenida (onboarding) de la primera vez: qué vio cada persona, su entidad, su canal y la autorización de datos.
//
// TODO(API): la API no tiene todavía un endpoint para que cada persona actualice su propio perfil (entidad o canal)
// ni para guardar la autorización de tratamiento de datos (Ley 1581 de 2012). Mientras tanto todo queda en
// localStorage, con una clave por usuario (perfil.id), y nada se envía al backend. Cuando exista, por ejemplo,
// PATCH /v1/yo con {entidad, canal, autorizacion_datos_en}, enviar estos datos allí y dejar esto solo como caché.

export const CANALES = [
  { valor: "presencial", etiqueta: "Presencial" },
  { valor: "telefonico", etiqueta: "Telefónico" },
  { valor: "virtual", etiqueta: "Virtual" },
  { valor: "escrito", etiqueta: "Escrito" },
] as const;

export type Canal = (typeof CANALES)[number]["valor"];

/** Entidades del piloto (datos de ejemplo). */
export const ENTIDADES = [
  "Secretaría de Movilidad",
  "Secretaría de Salud",
  "Secretaría de Hacienda",
  "Secretaría de Educación",
  "Secretaría de Integración Social",
  "Secretaría General",
  "Otra entidad",
] as const;

export type DatosBienvenida = {
  /** true cuando terminó o saltó la bienvenida: no vuelve a salir. */
  visto: boolean;
  entidad: string | null;
  canal: Canal | null;
  /** Fecha ISO en que autorizó el tratamiento de datos; null = pendiente. */
  autorizado_en: string | null;
};

const VACIO: DatosBienvenida = { visto: false, entidad: null, canal: null, autorizado_en: null };

/** En las pruebas la bienvenida no se muestra (las de otras pantallas no la esperan); sus pruebas la activan. */
export const ajustesBienvenida = { activa: import.meta.env.MODE !== "test" };

export const claveBienvenida = (usuarioId: string) => `cuidadores-play:bienvenida:${usuarioId}`;

const oyentes = new Set<() => void>();
const avisar = () => oyentes.forEach((oyente) => oyente());

export function escucharBienvenida(oyente: () => void): () => void {
  oyentes.add(oyente);
  return () => oyentes.delete(oyente);
}

export function leerBienvenida(usuarioId: string): DatosBienvenida {
  try {
    const crudo = localStorage.getItem(claveBienvenida(usuarioId));
    if (!crudo) return VACIO;
    const datos = JSON.parse(crudo) as Partial<DatosBienvenida>;
    const canal = CANALES.some((c) => c.valor === datos.canal) ? (datos.canal as Canal) : null;
    return {
      visto: datos.visto === true,
      entidad: typeof datos.entidad === "string" ? datos.entidad : null,
      canal,
      autorizado_en: typeof datos.autorizado_en === "string" ? datos.autorizado_en : null,
    };
  } catch {
    return VACIO;
  }
}

export function guardarBienvenida(usuarioId: string, cambios: Partial<DatosBienvenida>): void {
  const datos = { ...leerBienvenida(usuarioId), ...cambios };
  try {
    localStorage.setItem(claveBienvenida(usuarioId), JSON.stringify(datos));
  } catch {
    // Sin almacenamiento (modo privado estricto): la bienvenida puede volver a salir; no es grave.
  }
  avisar();
}

/** «Ver de nuevo la bienvenida» (Perfil): conserva entidad, canal y autorización; solo vuelve a mostrarla. */
export function reiniciarBienvenida(usuarioId: string): void {
  guardarBienvenida(usuarioId, { visto: false });
}

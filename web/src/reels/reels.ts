// Reels del día: catálogo estático en /reels/reels.json y elección por la habilidad más débil.

export type CitaReel = { entrada: string; pagina: number; texto: string };

export type Reel = {
  id: string;
  titulo: string;
  video: string;
  subtitulos: string;
  poster: string | null;
  duracion_s: number;
  dimension: string;
  habilidad: string;
  tema: string;
  tema_nombre: string;
  citas: CitaReel[];
};

const esObjeto = (x: unknown): x is Record<string, unknown> => typeof x === "object" && x !== null;
const esTexto = (x: unknown): x is string => typeof x === "string" && x.length > 0;

/** Se queda con los reels bien formados; un reel roto no tumba a los demás. */
export function leerCatalogo(datos: unknown): Reel[] {
  if (!esObjeto(datos) || !Array.isArray(datos.reels)) return [];
  return datos.reels.flatMap((r: unknown): Reel[] => {
    if (!esObjeto(r) || !esTexto(r.id) || !esTexto(r.video) || !esTexto(r.subtitulos) || !esTexto(r.habilidad)) return [];
    const citas = Array.isArray(r.citas)
      ? r.citas.filter(
          (c: unknown): c is CitaReel => esObjeto(c) && esTexto(c.entrada) && typeof c.pagina === "number" && esTexto(c.texto),
        )
      : [];
    return [
      {
        id: r.id,
        titulo: esTexto(r.titulo) ? r.titulo : "Reel del día",
        video: r.video,
        subtitulos: r.subtitulos,
        poster: esTexto(r.poster) ? r.poster : null,
        duracion_s: typeof r.duracion_s === "number" ? r.duracion_s : 30,
        dimension: esTexto(r.dimension) ? r.dimension : "",
        habilidad: r.habilidad,
        tema: esTexto(r.tema) ? r.tema : "",
        tema_nombre: esTexto(r.tema_nombre) ? r.tema_nombre : "",
        citas,
      },
    ];
  });
}

/**
 * Elige el reel del día. Con uno solo, ese. Con varios, el de la habilidad más débil
 * (menor p_dominio). Sin dominio conocido, el de la habilidad que se practica ahora o el primero.
 */
export function elegirReel(reels: Reel[], pDominio: Record<string, number> | null, habilidadActual?: string | null): Reel | null {
  if (reels.length === 0) return null;
  if (reels.length === 1) return reels[0];
  if (pDominio) {
    const conDato = reels.filter((r) => typeof pDominio[r.habilidad] === "number");
    if (conDato.length > 0) {
      return conDato.reduce((debil, r) => (pDominio[r.habilidad] < pDominio[debil.habilidad] ? r : debil));
    }
  }
  return reels.find((r) => r.habilidad === habilidadActual) ?? reels[0];
}

/** p_dominio por habilidad a partir de GET /v1/yo/dominio; null si no tiene la forma esperada. */
export function pDominioDesde(datos: unknown): Record<string, number> | null {
  if (!esObjeto(datos) || !Array.isArray(datos.dimensiones)) return null;
  const salida: Record<string, number> = {};
  for (const d of datos.dimensiones) {
    if (!esObjeto(d) || !Array.isArray(d.habilidades)) continue;
    for (const h of d.habilidades) {
      if (esObjeto(h) && esTexto(h.id) && typeof h.p_dominio === "number") salida[h.id] = h.p_dominio;
    }
  }
  return Object.keys(salida).length > 0 ? salida : null;
}

/** Pixel art de la sede: cada figura es una grilla de colores que se dibuja con box-shadow (un cuadrito por celda). */

type Celda = string | null;
type Grilla = Celda[][];

export type Cara = "neutral" | "alarma" | "molesta" | "feliz" | "aburrida" | "calma" | "tensa";

export type Persona = {
  estilo: "largo" | "bob" | "corto" | "puntas" | "mono" | "calvo" | "gorra" | "rizado";
  pelo: string;
  piel: string;
  pantalon: string;
  camisa?: string;
  saco?: string;
  corbata?: string;
  cuello?: string;
  gafas?: string;
  mejilla?: string;
  bigote?: string;
  gorra?: string;
  sentado?: boolean;
};

const OJO = "#1d1a1f";
const BOCA = "#8c3b30";
const BOCA_O = "#4a1414";

function lienzo(h: number, w = 16): Grilla {
  const g: Grilla = [];
  for (let y = 0; y < h; y++) g.push(new Array<Celda>(w).fill(null));
  return g;
}
function pon(g: Grilla, x: number, y: number, c: Celda) {
  if (y >= 0 && y < g.length && x >= 0 && x < g[0].length) g[y][x] = c;
}
function fila(g: Grilla, y: number, a: number, b: number, c: Celda) {
  for (let x = a; x <= b; x++) pon(g, x, y, c);
}
function col(g: Grilla, x: number, a: number, b: number, c: Celda) {
  for (let y = a; y <= b; y++) pon(g, x, y, c);
}
function oscuro(hex: string, f: number) {
  const n = parseInt(hex.slice(1), 16);
  const r = Math.round(((n >> 16) & 255) * f);
  const gg = Math.round(((n >> 8) & 255) * f);
  const b = Math.round((n & 255) * f);
  return "#" + ((1 << 24) + (r << 16) + (gg << 8) + b).toString(16).slice(1);
}

export function sombra(g: Grilla, s: number) {
  const out: string[] = [];
  for (let y = 0; y < g.length; y++)
    for (let x = 0; x < g[y].length; x++) {
      const c = g[y][x];
      if (c) out.push(`${(x + 1) * s}px ${(y + 1) * s}px 0 0 ${c}`);
    }
  return out.join(",");
}
export function silueta(g: Grilla): Grilla {
  return g.map((r) => r.map((c) => (c ? "#ffffff" : null)));
}
function deTexto(rows: string[], pal: Record<string, string>): Grilla {
  return rows.map((r) => r.split("").map((ch) => pal[ch] ?? null));
}

function boca(g: Grilla, a: Cara, y: number) {
  if (a === "feliz" || a === "calma") {
    pon(g, 6, y, BOCA);
    pon(g, 9, y, BOCA);
    fila(g, y + 1, 7, 8, BOCA);
  } else if (a === "alarma") {
    fila(g, y, 7, 8, BOCA_O);
    fila(g, y + 1, 7, 8, BOCA_O);
  } else if (a === "molesta") {
    fila(g, y, 7, 8, BOCA_O);
    pon(g, 6, y + 1, BOCA_O);
    pon(g, 9, y + 1, BOCA_O);
  } else fila(g, y, 7, 8, BOCA);
}

function cara(g: Grilla, o: Persona, a: Cara) {
  const mej = o.mejilla ?? "#f2a0a0";
  if (o.gafas) {
    const F = o.gafas;
    const L = "#dcebfb";
    fila(g, 5, 4, 11, F);
    fila(g, 8, 4, 11, F);
    [6, 7].forEach((y) => {
      pon(g, 4, y, F);
      pon(g, 7, y, F);
      pon(g, 8, y, F);
      pon(g, 11, y, F);
      fila(g, y, 5, 6, L);
      fila(g, y, 9, 10, L);
    });
    pon(g, 4, 9, mej);
    pon(g, 11, 9, mej);
    if (a === "calma") {
      fila(g, 7, 5, 6, OJO);
      fila(g, 7, 9, 10, OJO);
    } else {
      pon(g, 6, 6, OJO);
      pon(g, 6, 7, OJO);
      pon(g, 9, 6, OJO);
      pon(g, 9, 7, OJO);
    }
    if (a === "molesta" || a === "tensa") {
      pon(g, 6, 4, OJO);
      pon(g, 9, 4, OJO);
    }
    boca(g, a === "tensa" ? "neutral" : a, 9);
    return;
  }
  pon(g, 4, 8, mej);
  pon(g, 11, 8, mej);
  if (a === "feliz") {
    pon(g, 4, 7, OJO); pon(g, 5, 6, OJO); pon(g, 6, 7, OJO);
    pon(g, 9, 7, OJO); pon(g, 10, 6, OJO); pon(g, 11, 7, OJO);
  } else if (a === "molesta") {
    pon(g, 5, 7, OJO); pon(g, 10, 7, OJO);
    pon(g, 5, 5, OJO); pon(g, 6, 6, OJO); pon(g, 10, 5, OJO); pon(g, 9, 6, OJO);
  } else if (a === "aburrida" || a === "calma") {
    pon(g, 5, 7, OJO); pon(g, 10, 7, OJO);
  } else {
    pon(g, 5, 6, OJO); pon(g, 5, 7, OJO); pon(g, 10, 6, OJO); pon(g, 10, 7, OJO);
  }
  if (o.bigote) fila(g, 9, 6, 9, o.bigote);
  boca(g, a, o.bigote ? 10 : 9);
}

export function persona(o: Persona, a: Cara): Grilla {
  const sentado = !!o.sentado;
  const g = lienzo(sentado ? 20 : 21);
  const P = o.piel;
  const H = o.pelo;
  for (let y = 3; y <= 9; y++) fila(g, y, 4, 11, P);
  fila(g, 10, 5, 10, P);
  switch (o.estilo) {
    case "largo":
      fila(g, 0, 4, 11, H); fila(g, 1, 3, 12, H); fila(g, 2, 2, 13, H); fila(g, 3, 2, 13, H);
      col(g, 2, 4, 11, H); col(g, 3, 4, 11, H); col(g, 12, 4, 11, H); col(g, 13, 4, 11, H);
      pon(g, 4, 10, H); pon(g, 11, 10, H);
      break;
    case "bob":
      fila(g, 0, 4, 11, H); fila(g, 1, 3, 12, H); fila(g, 2, 2, 13, H); fila(g, 3, 2, 13, H);
      col(g, 2, 4, 9, H); col(g, 3, 4, 9, H); col(g, 12, 4, 9, H); col(g, 13, 4, 9, H);
      break;
    case "corto":
      fila(g, 0, 5, 10, H); fila(g, 1, 3, 12, H); fila(g, 2, 3, 12, H); fila(g, 3, 3, 6, H); fila(g, 3, 10, 12, H);
      col(g, 3, 4, 5, H); col(g, 12, 4, 5, H);
      pon(g, 3, 6, P); pon(g, 12, 6, P); pon(g, 3, 7, P); pon(g, 12, 7, P);
      break;
    case "puntas":
      pon(g, 4, 0, H); pon(g, 7, 0, H); pon(g, 10, 0, H);
      fila(g, 1, 3, 12, H); fila(g, 2, 3, 12, H); fila(g, 3, 3, 12, H);
      col(g, 3, 4, 5, H); col(g, 12, 4, 5, H);
      pon(g, 3, 6, P); pon(g, 12, 6, P);
      break;
    case "mono":
      fila(g, 0, 6, 9, H); fila(g, 1, 4, 11, H); fila(g, 2, 3, 12, H); fila(g, 3, 3, 12, H);
      col(g, 3, 4, 7, H); col(g, 12, 4, 7, H);
      break;
    case "calvo":
      fila(g, 1, 5, 10, P); fila(g, 2, 4, 11, P);
      col(g, 3, 3, 6, H); col(g, 12, 3, 6, H); pon(g, 4, 3, H); pon(g, 11, 3, H);
      break;
    case "gorra": {
      const G = o.gorra ?? "#2f6fd6";
      fila(g, 0, 5, 10, G); fila(g, 1, 4, 11, G); fila(g, 2, 3, 12, G); fila(g, 3, 2, 13, oscuro(G, 0.72));
      col(g, 3, 4, 5, H); col(g, 12, 4, 5, H);
      break;
    }
    case "rizado":
      pon(g, 3, 0, H); fila(g, 0, 5, 10, H); pon(g, 12, 0, H);
      fila(g, 1, 2, 13, H); fila(g, 2, 2, 13, H); fila(g, 3, 2, 13, H);
      col(g, 2, 4, 7, H); col(g, 3, 4, 6, H); col(g, 12, 4, 6, H); col(g, 13, 4, 7, H);
      break;
  }
  const T = o.saco ?? o.camisa ?? "#888888";
  const B = oscuro(T, 0.8);
  for (let y = 11; y <= 15; y++) fila(g, y, 5, 10, T);
  col(g, 4, 12, 14, B); col(g, 11, 12, 14, B);
  pon(g, 4, 15, P); pon(g, 11, 15, P);
  if (o.saco) {
    fila(g, 11, 6, 9, "#ffffff"); pon(g, 6, 12, "#ffffff"); pon(g, 9, 12, "#ffffff");
    col(g, 7, 12, 14, o.corbata ?? "#333333"); col(g, 8, 12, 14, o.corbata ?? "#333333");
  } else if (o.cuello) {
    pon(g, 6, 11, o.cuello); pon(g, 9, 11, o.cuello);
  }
  const Pa = o.pantalon;
  const Z = "#1a1a1a";
  if (sentado) {
    fila(g, 16, 4, 11, Pa); fila(g, 17, 4, 11, Pa);
    fila(g, 18, 5, 6, Pa); fila(g, 18, 9, 10, Pa);
    fila(g, 19, 4, 6, Z); fila(g, 19, 9, 11, Z);
  } else {
    fila(g, 16, 5, 10, Pa); fila(g, 17, 5, 10, Pa);
    col(g, 5, 18, 19, Pa); col(g, 6, 18, 19, Pa); col(g, 9, 18, 19, Pa); col(g, 10, 18, 19, Pa);
    fila(g, 20, 4, 6, Z); fila(g, 20, 9, 11, Z);
  }
  cara(g, o, a);
  return g;
}

export type Visitante = { pelo: string; ropa: string; piel: string; corto?: boolean };

/** La persona que llega a la ventanilla, vista de espaldas. frame 0 = quieta, 1 y 2 = pasos. */
export function espalda(v: Visitante, frame: number): Grilla {
  const g = lienzo(21);
  const H = v.pelo;
  const N = v.ropa;
  const NB = oscuro(v.ropa, 0.75);
  const P = v.piel;
  const Z = "#1a1a1a";
  fila(g, 0, 4, 11, H);
  fila(g, 1, 3, 12, H);
  const finPelo = v.corto ? 7 : 8;
  for (let y = 2; y <= finPelo; y++) fila(g, y, v.corto ? 3 : 2, v.corto ? 12 : 13, H);
  if (!v.corto) fila(g, 9, 3, 12, H);
  else { fila(g, 8, 4, 11, P); fila(g, 9, 5, 10, P); }
  fila(g, 10, 6, 9, P);
  for (let y = 11; y <= 15; y++) fila(g, y, 5, 10, N);
  col(g, 4, 11, 14, NB); col(g, 11, 11, 14, NB); pon(g, 4, 15, P); pon(g, 11, 15, P);
  fila(g, 16, 5, 10, N); fila(g, 17, 4, 11, N);
  if (frame === 1) { pon(g, 6, 18, P); fila(g, 19, 5, 6, Z); col(g, 9, 18, 19, P); fila(g, 20, 9, 10, Z); }
  else if (frame === 2) { col(g, 6, 18, 19, P); fila(g, 20, 5, 6, Z); pon(g, 9, 18, P); fila(g, 19, 9, 10, Z); }
  else { col(g, 6, 18, 19, P); col(g, 9, 18, 19, P); fila(g, 20, 5, 6, Z); fila(g, 20, 9, 10, Z); }
  return g;
}

export function cerros() {
  const w = 43;
  const h = 12;
  const g = lienzo(h, w);
  let pico = 0;
  let py = h;
  for (let x = 0; x < w; x++) {
    const a = Math.max(2, Math.min(11, Math.round(6 + 3 * Math.sin(x / 5.5 + 0.6) + 1.5 * Math.sin(x / 2.3))));
    for (let y = h - a; y < h; y++) g[y][x] = "#6fa85e";
    if (x >= 12 && x <= 30 && h - a < py) { py = h - a; pico = x; }
    const b = Math.max(1, Math.round(3 + 1.6 * Math.sin(x / 3.7 + 2)));
    for (let y = h - b; y < h; y++) g[y][x] = "#4f8a45";
  }
  return { g, pico, py };
}

export const PLANTA = deTexto(
  [
    ".....G......",
    "...G.GG.G...",
    "..GGgGGgGG..",
    ".GgGGgGGgGG.",
    "..GGgGGgGG..",
    ".GGgG.GgGG..",
    "..G.GGG.G...",
    ".....g......",
    "..PPPPPPPP..",
    "..pppppppp..",
    "...pppppp...",
    "...pppppp...",
    "...pppppp...",
    "....pppp....",
  ],
  { G: "#3f8f3a", g: "#2f6e2b", p: "#c4553a", P: "#a8432c" },
);

export type Icono = "!" | "enojo" | "puntos" | "nota" | "gota" | "mareo";
const PAL_ICONO = { r: "#e03131", k: "#1d1a1f", b: "#1c7ed6", c: "#4dabf7", y: "#f2b705" };
const ICONOS: Record<Icono, string[]> = {
  "!": ["...r...", "..rrr..", "..rrr..", "..rrr..", "...r...", ".......", "...r..."],
  enojo: [".r...r.", "rr...rr", ".......", ".......", ".......", "rr...rr", ".r...r."],
  puntos: [".......", ".......", ".......", ".k.k.k.", ".......", ".......", "......."],
  nota: ["....bb.", "....b.b", "....b..", "....b..", "..bbb..", ".bbbb..", "..bb..."],
  gota: ["...c...", "...c...", "..ccc..", ".ccccc.", ".ccccc.", "..ccc..", "......."],
  mareo: ["y.....y", ".y.k.y.", "..kkk..", ".kk.kk.", "..kkk..", ".y.k.y.", "y.....y"],
};
export const ICON_SH = Object.fromEntries(
  (Object.keys(ICONOS) as Icono[]).map((k) => [k, sombra(deTexto(ICONOS[k], PAL_ICONO), 4)]),
) as Record<Icono, string>;

const CACHE = new Map<string, string>();
/** Sombra en caché: la misma figura con la misma cara se calcula una sola vez. */
export function spr(clave: string, hacer: () => Grilla, s = 5) {
  let v = CACHE.get(clave);
  if (!v) {
    v = sombra(hacer(), s);
    CACHE.set(clave, v);
  }
  return v;
}

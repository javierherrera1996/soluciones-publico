import { useEffect, useLayoutEffect, useReducer, useRef, useState } from "react";
import { Link } from "react-router";
import { CASOS, type Caso, type Fx, type ModoSala, type Paso, type Quien } from "./casos";
import { cerros, espalda, ICON_SH, PLANTA, persona, silueta, sombra, spr, type Cara, type Icono, type Persona } from "./sprites";
import "./sede.css";

const TICK = 100;
const CPT = 4;
const LAURA_X = 390;
const COLEGA_X = 650;
const CDN_X = 390;
const CDN_Y0 = 425;
const CDN_Y1 = 305;
const CAIDO = 6;

const LAURA: Persona = { estilo: "largo", pelo: "#1b1820", piel: "#f3c6a5", camisa: "#d63a3a", cuello: "#ffffff", pantalon: "#2b2d42", gafas: "#1b1820", mejilla: "#f19a9a" };
const COLEGA: Persona = { estilo: "corto", pelo: "#1b1820", piel: "#f0c8a8", saco: "#2a2b33", corbata: "#3b3d48", pantalon: "#2a2b33", gafas: "#1b1820" };
const SALA: (Persona & { x: number })[] = [
  { x: 35, estilo: "mono", pelo: "#c9ccd6", piel: "#f1c9a5", camisa: "#8e5bb5", pantalon: "#3b3550" },
  { x: 125, estilo: "gorra", pelo: "#2b1d14", gorra: "#2f6fd6", piel: "#c68a5e", camisa: "#3f9b4f", pantalon: "#2b3b5e", mejilla: "#d98a6a" },
  { x: 215, estilo: "corto", pelo: "#5a3a22", piel: "#e8b796", camisa: "#f08a3c", pantalon: "#2b3b5e" },
  { x: 515, estilo: "largo", pelo: "#4a2c1a", piel: "#e0a87c", camisa: "#2fb5a7", pantalon: "#3a3a3a", mejilla: "#e88f78" },
  { x: 635, estilo: "puntas", pelo: "#2a1a12", piel: "#c08060", saco: "#1d1d24", corbata: "#b02a2a", pantalon: "#1d1d24", mejilla: "#d98a6a" },
  { x: 755, estilo: "rizado", pelo: "#141414", piel: "#8a5a3c", camisa: "#f2c14e", pantalon: "#2b3b5e", mejilla: "#a8674a" },
  { x: 875, estilo: "calvo", pelo: "#b9b9b9", piel: "#e8b796", camisa: "#8b5a2b", pantalon: "#4a3b2b", bigote: "#b9b9b9" },
  { x: 995, estilo: "bob", pelo: "#2b1d14", piel: "#f1c6a3", camisa: "#e85d8f", pantalon: "#3a3a3a" },
  { x: 1115, estilo: "corto", pelo: "#111111", piel: "#a86e48", camisa: "#7fb2e5", pantalon: "#2b3b5e", mejilla: "#c27a5a" },
];
const CERROS = cerros();
const CERROS_SH = sombra(CERROS.g, 10);
const PLANTA_SH = sombra(PLANTA, 5);

type Veredicto = { ok: boolean; fb: string };
type Estado = {
  caso: number;
  cola: Paso[];
  t: number;
  n: number;
  reloj: number;
  tried: number[][];
  primer: (boolean | null)[];
  ver: Veredicto | null;
  opSel: Veredicto | null;
  fin: boolean;
  llego: boolean;
  sala: ModoSala;
  laura: NonNullable<Fx["laura"]>;
  colega: NonNullable<Fx["colega"]>;
  cdn: NonNullable<Fx["cdn"]>;
  pantalla: NonNullable<Fx["pantalla"]>;
  cae: boolean;
  animo: number;
  salaT: number;
  lauraT: number;
  colegaT: number;
  cdnT: number;
};
type Accion = { tipo: "tick" } | { tipo: "tocar" } | { tipo: "elegir"; i: number } | { tipo: "iniciar"; caso: number };

function aplicar(s: Estado, p: Paso | undefined): Estado {
  if (!p || !("fx" in p) || !p.fx) return s;
  const fx = p.fx;
  const o = { ...s };
  if (fx.sala && fx.sala !== s.sala) { o.sala = fx.sala; o.salaT = 0; }
  if (fx.laura && fx.laura !== s.laura) { o.laura = fx.laura; o.lauraT = 0; }
  if (fx.colega && fx.colega !== s.colega) { o.colega = fx.colega; o.colegaT = 0; }
  if (fx.cdn && fx.cdn !== s.cdn) { o.cdn = fx.cdn; o.cdnT = 0; }
  if (fx.pantalla) o.pantalla = fx.pantalla;
  if (fx.cae !== undefined) o.cae = fx.cae;
  if (fx.animo !== undefined) o.animo = fx.animo;
  return o;
}

function inicial(caso: number): Estado {
  const c = CASOS[caso];
  const cola: Paso[] = [...c.intro, ...c.menus.map((_, m): Paso => ({ t: "menu", m })), { t: "fin" }];
  const s: Estado = {
    caso, cola, t: 0, n: 0, reloj: 0,
    tried: c.menus.map(() => []), primer: c.menus.map(() => null),
    ver: null, opSel: null, fin: false, llego: !c.visitante,
    sala: "espera", laura: "normal", colega: "normal", cdn: "normal", pantalla: "normal", cae: false, animo: 50,
    salaT: 0, lauraT: 0, colegaT: 0, cdnT: 0,
  };
  return aplicar(s, cola[0]);
}

function avanzar(s: Estado): Estado {
  const actual = s.cola[0];
  const cola = s.cola.slice(1);
  let o: Estado = { ...s, cola, t: 0, n: 0, llego: s.llego || actual?.t === "camina" };
  if (!cola.length || cola[0].t === "fin") o.fin = true;
  o = aplicar(o, cola[0]);
  return o;
}

function reductor(s: Estado, a: Accion): Estado {
  if (a.tipo === "iniciar") return inicial(a.caso);
  const p = s.cola[0];
  if (s.fin || !p) return s;
  if (a.tipo === "tick") {
    const b = { ...s, t: s.t + TICK, reloj: s.reloj + TICK, salaT: s.salaT + TICK, lauraT: s.lauraT + TICK, colegaT: s.colegaT + TICK, cdnT: s.cdnT + TICK };
    if (p.t === "pausa" || p.t === "camina" || p.t === "respira") return b.t >= p.dur ? avanzar(b) : b;
    if (p.t === "dice") {
      const n = Math.min(p.txt.length, s.n + CPT);
      const ver = n >= p.txt.length && p.veredicto && s.opSel ? s.opSel : s.ver;
      return { ...b, n, ver };
    }
    return b;
  }
  if (a.tipo === "tocar") {
    if (p.t !== "dice") return s;
    if (s.n < p.txt.length) return { ...s, n: p.txt.length, ver: p.veredicto && s.opSel ? s.opSel : s.ver };
    return avanzar(s);
  }
  if (p.t !== "menu" || s.tried[p.m].includes(a.i)) return s;
  const op = CASOS[s.caso].menus[p.m].ops[a.i];
  const tried = s.tried.map((x, k) => (k === p.m && !op.ok ? [...x, a.i] : x));
  const primer = s.primer.map((x, k) => (k === p.m && x === null ? op.ok : x));
  const cola = [...op.pasos, ...(op.ok ? [] : [p]), ...s.cola.slice(1)];
  return aplicar({ ...s, cola, tried, primer, t: 0, n: 0, ver: null, opSel: { ok: op.ok, fb: op.fb } }, cola[0]);
}

function salaAnimo(modo: ModoSala, i: number): { a: Cara; e: Icono | null } {
  if (modo === "alarma") return { a: "alarma", e: [0, 2, 3, 4, 6, 8].includes(i) ? "!" : null };
  if (modo === "molesta") {
    if ([1, 4, 7].includes(i)) return { a: "molesta", e: "enojo" };
    if ([0, 3, 6].includes(i)) return { a: "alarma", e: "!" };
    return { a: "molesta", e: null };
  }
  if (modo === "calma") return { a: "feliz", e: [0, 3, 5, 8].includes(i) ? "nota" : null };
  const ab = [2, 6].includes(i);
  return { a: ab ? "aburrida" : "neutral", e: ab ? "puntos" : null };
}
function pop(t: number) {
  if (t < 0) return 0;
  if (t < 100) return 0.4;
  if (t < 200) return 1.2;
  return 1;
}

const NOMBRES: Record<Quien, [string, string]> = {
  cdn: ["", "#2a3550"],
  laura: ["LAURA", "#c92a2a"],
  piensa: ["LAURA · PIENSA", "#c92a2a"],
  colega: ["COLEGA", "#3b3d48"],
  abuela: ["SEÑORA DE LA SALA", "#6b3fa0"],
  senor: ["SEÑOR DE LA SALA", "#1d1d24"],
};

/** Estrellas guardadas en este celular (todavía no cuentan para la liga). */
const CLAVE = "sede-estrellas";
function leerEstrellas(): Record<string, number> {
  try {
    return JSON.parse(localStorage.getItem(CLAVE) ?? "{}") as Record<string, number>;
  } catch {
    return {};
  }
}
function guardarEstrellas(id: string, n: number) {
  const e = leerEstrellas();
  if ((e[id] ?? 0) < n) {
    e[id] = n;
    try { localStorage.setItem(CLAVE, JSON.stringify(e)); } catch { /* sin almacenamiento */ }
  }
}

function Estrellas({ n, de = 3 }: { n: number; de?: number }) {
  return (
    <span className="sede-estrellas" role="img" aria-label={`${n} de ${de} estrellas`}>
      {Array.from({ length: de }, (_, i) => (
        <svg key={i} viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
          <path d="M12 2.5l2.9 6.1 6.6.8-4.9 4.6 1.3 6.6L12 17.3l-5.9 3.3 1.3-6.6-4.9-4.6 6.6-.8z" fill={i < n ? "#f2b705" : "none"} stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" />
        </svg>
      ))}
    </span>
  );
}

/** /jugar/la-sede: lista de casos y el juego. */
export function JugarSede() {
  const [caso, setCaso] = useState<number | null>(null);
  const [estrellas, setEstrellas] = useState(leerEstrellas);
  if (caso === null) {
    return (
      <div className="juego-pantalla sede-lista">
        <header className="juego-encabezado">
          <h1>La sede</h1>
          <p className="secundario">Retos en la ventanilla. Elige qué hace Laura y mira cómo reacciona la gente. Cada caso sale del Manual.</p>
        </header>
        <ul className="sede-casos">
          {CASOS.map((c, i) => (
            <li key={c.id} className="sede-caso">
              <div className="sede-caso-cabeza">
                <span className={`sede-eje sede-eje-${c.eje === "Técnica" ? "tecnica" : c.eje === "Estratégica" ? "estrategica" : "socio"}`}>{c.eje}</span>
                <Estrellas n={estrellas[c.id] ?? 0} />
              </div>
              <h2>{c.titulo}</h2>
              <p className="secundario">{c.descripcion}</p>
              <p className="sede-habilidad">Entrena: {c.habilidad}</p>
              <button type="button" className="boton boton-principal" onClick={() => setCaso(i)}>
                {estrellas[c.id] ? "Jugar otra vez" : "Jugar"}
              </button>
            </li>
          ))}
        </ul>
        <Link to="/jugar" className="sede-volver">Volver a Practicar</Link>
      </div>
    );
  }
  return (
    <Partida
      key={caso}
      caso={caso}
      salir={() => { setEstrellas(leerEstrellas()); setCaso(null); }}
      siguiente={() => { setEstrellas(leerEstrellas()); setCaso((caso + 1) % CASOS.length); }}
    />
  );
}

function Partida({ caso, salir, siguiente }: { caso: number; salir: () => void; siguiente: () => void }) {
  const c: Caso = CASOS[caso];
  const [s, dispatch] = useReducer(reductor, caso, inicial);
  const [escala, setEscala] = useState(0.5);
  const marco = useRef<HTMLDivElement>(null);
  const primeraOpcion = useRef<HTMLButtonElement>(null);
  const continuar = useRef<HTMLButtonElement>(null);
  const finRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    const iv = setInterval(() => dispatch({ tipo: "tick" }), TICK);
    return () => clearInterval(iv);
  }, []);
  useLayoutEffect(() => {
    const el = marco.current;
    if (!el) return;
    const medir = () => setEscala(el.clientWidth / 1280);
    medir();
    const ro = new ResizeObserver(medir);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const p = s.cola[0];
  const enMenu = p?.t === "menu" && !s.fin;
  const enDice = p?.t === "dice" && !s.fin;
  const pasoActual = s.cola.length;
  useEffect(() => {
    if (enMenu) primeraOpcion.current?.focus();
    else if (enDice) continuar.current?.focus();
  }, [enMenu, enDice, pasoActual]);

  const aciertos = s.primer.filter((x) => x === true).length;
  const nEstrellas = 1 + aciertos;
  const xp = 10 + 20 * aciertos;
  useEffect(() => {
    if (s.fin) {
      guardarEstrellas(c.id, nEstrellas);
      finRef.current?.focus();
    }
  }, [s.fin, c.id, nEstrellas]);

  // ---------- escena ----------
  const enPower = p?.t === "respira";
  const tR = enPower ? s.t : -1;
  const lCara: Cara = ({ tensa: "tensa", brava: "molesta", respira: "calma", calma: "calma", amable: "feliz", normal: "neutral" } as const)[s.laura];
  let lauraSh = spr("laura-" + lCara, () => persona(LAURA, lCara));
  if (enPower && tR >= 2400 && tR < 2950 && Math.floor(tR / 100) % 2 === 0) lauraSh = spr("laura-blanca", () => silueta(persona(LAURA, "calma")));
  const cCara: Cara = s.colega === "alarma" ? "alarma" : s.colega === "feliz" ? "feliz" : "neutral";
  const colegaSh = spr("colega-" + cCara, () => persona(COLEGA, cCara));

  let cdnY = s.llego ? CDN_Y1 : CDN_Y0;
  let frame = 0;
  if (p?.t === "camina" && !s.llego) {
    const k = Math.min(1, s.t / p.dur);
    cdnY = Math.round((CDN_Y0 + (CDN_Y1 - CDN_Y0) * k) / 5) * 5;
    frame = 1 + (Math.floor(s.t / 200) % 2);
    if (frame === 1) cdnY -= 5;
  }
  let dx = 0;
  if ((s.cdn === "brava" || s.cdn === "furiosa") && s.cdnT < 650) dx = (Math.floor(s.cdnT / 100) % 2 ? 1 : -1) * (s.cdn === "furiosa" ? 8 : 4);
  const cdnX = CDN_X + dx;

  const globos: { x: number; y: number; sh: string; esc: number; k: string }[] = [];
  const globo = (k: string, x: number, y: number, icono: Icono | null, tt: number) => {
    const e = pop(tt);
    if (icono && e > 0) globos.push({ k, x: x + 44, y: y - 44, sh: ICON_SH[icono], esc: e });
  };
  globo("l", LAURA_X, 150, ({ tensa: "gota", brava: "enojo" } as Record<string, Icono>)[s.laura] ?? null, s.lauraT);
  globo("c", COLEGA_X, 150, ({ alarma: "!", feliz: "nota" } as Record<string, Icono>)[s.colega] ?? null, s.colegaT);
  if (c.visitante) globo("v", cdnX, cdnY, ({ brava: "enojo", furiosa: "enojo", suave: "puntos", confundida: "puntos", feliz: "nota" } as Record<string, Icono>)[s.cdn] ?? null, s.cdnT);
  let orden = 0;
  SALA.forEach((o, i) => {
    if (s.cae && i === CAIDO) { globo("mareo", o.x + 14, 384, "mareo", s.salaT); return; }
    const m = salaAnimo(s.sala, i);
    if (m.e) { globo("s" + i, o.x, 392, m.e, s.salaT - orden * 90); orden++; }
  });

  const anillos = enPower
    ? [700, 1400, 2100, 2400].flatMap((t0) => {
        const d = tR - t0;
        if (d < 0 || d > 700) return [];
        const k = d / 700;
        const size = Math.round((60 + k * (t0 === 2400 ? 380 : 220)) / 10) * 10;
        return [{ k: t0, x: 430 - size / 2, y: 185 - size / 2, size, op: 1 - k, color: t0 === 2400 ? "#ffd43b" : "#69db7c" }];
      })
    : [];
  const chispas: { x: number; y: number; size: number; color: string }[] = [];
  if (enPower && tR > 150) {
    const cuantas = tR < 1400 ? 8 : tR < 2100 ? 16 : 26;
    const colores = ["#ffe066", "#ffffff", "#8ce99a"];
    for (let i = 0; i < cuantas; i++) {
      const sp = 0.07 + (i % 5) * 0.025;
      const ph = (i * 47) % 200;
      const yy = 250 - ((tR * sp + ph) % 230);
      const xx = 430 + (((i * 37) % 140) - 70);
      chispas.push({ x: Math.round(xx / 5) * 5, y: Math.round(yy / 5) * 5, size: i % 4 === 0 ? 10 : 5, color: colores[i % 3] });
    }
  }
  const dimOp = enPower ? Math.min(1, tR / 300) * (tR > 2900 ? Math.max(0, 1 - (tR - 2900) / 300) : 1) : 0;
  const pilarW = !enPower ? 0 : tR < 700 ? 24 : tR < 1400 ? 48 : tR < 2100 ? 72 : tR < 2400 ? 96 : 180;
  const flashOp = enPower && tR >= 2400 && tR < 2500 ? 0.9 : enPower && tR >= 2500 && tR < 2700 ? 0.45 : 0;
  const lleno = enPower ? (tR < 700 ? 3 : tR < 1400 ? 5 : tR < 2100 ? 7 : tR < 2400 ? 9 : 10) : 10;
  const piensa = p?.t === "dice" && p.who === "piensa";
  const buff = (s.laura === "calma" || s.laura === "amable") && !enPower;

  // ---------- diálogo ----------
  let quien = "";
  let colorQuien = "#1d1a1f";
  let texto = "";
  let italica = false;
  if (p?.t === "dice") {
    const [nombre, color] = NOMBRES[p.who];
    quien = p.who === "cdn" ? c.nombreVisitante : nombre;
    colorQuien = color;
    texto = p.txt.slice(0, s.n);
    italica = p.who === "piensa";
  } else if (p?.t === "respira") {
    quien = "POWER-UP";
    colorQuien = "#e8590c";
    texto = p.segs.filter((sg) => s.t >= sg[0]).map((sg) => sg[1]).join("");
  } else if (p?.t === "menu") {
    texto = c.menus[p.m].q;
  }
  const completo = p?.t === "dice" && s.n >= p.txt.length;

  return (
    <div className="juego-pantalla sede-partida">
      <header className="sede-cabeza">
        <button type="button" className="sede-salir" onClick={salir}>‹ Casos</button>
        <div>
          <span className={`sede-eje sede-eje-${c.eje === "Técnica" ? "tecnica" : c.eje === "Estratégica" ? "estrategica" : "socio"}`}>{c.eje}</span>
          <h1 className="sede-titulo">{c.titulo}</h1>
        </div>
      </header>

      <div className="sede-marco" ref={marco} aria-hidden="true">
        <div className="sede-escena" style={{ transform: `scale(${escala})` }}>
          <div className="px" style={{ left: 0, top: 0, width: 1280, height: 190, background: "#efe2cc" }} />
          <div className="px" style={{ left: 0, top: 156, width: 1280, height: 8, background: "#e2d0b0" }} />
          <div className="px" style={{ left: 0, top: 182, width: 1280, height: 8, background: "#b08f66" }} />
          <div className="px" style={{ left: 40, top: 20, width: 440, height: 132, background: "#3a3f4b" }} />
          <div className="px capa" style={{ left: 46, top: 26, width: 428, height: 120, overflow: "hidden", background: "linear-gradient(#a9d8f2, #e3f3fb)" }}>
            <div className="px" style={{ left: 60, top: 18, width: 50, height: 10, background: "#fff" }} />
            <div className="px" style={{ left: 50, top: 28, width: 80, height: 10, background: "#fff" }} />
            <div className="px" style={{ left: 300, top: 30, width: 40, height: 10, background: "#fff" }} />
            <div className="px" style={{ left: 290, top: 40, width: 70, height: 10, background: "#fff" }} />
            <div className="px" style={{ left: -10, top: -10, width: 10, height: 10, boxShadow: CERROS_SH }} />
            <div className="px" style={{ left: CERROS.pico * 10 - 15, top: CERROS.py * 10 - 24, width: 20, height: 14, background: "#fff" }} />
            <div className="px" style={{ left: CERROS.pico * 10 - 15, top: CERROS.py * 10 - 30, width: 20, height: 6, background: "#c92a2a" }} />
          </div>
          <div className="px" style={{ left: 186, top: 26, width: 6, height: 120, background: "#3a3f4b" }} />
          <div className="px" style={{ left: 328, top: 26, width: 6, height: 120, background: "#3a3f4b" }} />
          <div className="px" style={{ left: 34, top: 150, width: 452, height: 8, background: "#d6c4a3" }} />

          <div className={`px sede-pantalla${s.pantalla === "caida" ? " caida" : ""}`}>
            {s.pantalla === "caida" ? (
              <>
                <div className="sede-pantalla-l1">SIN SISTEMA</div>
                <div className="sede-pantalla-l2 sede-parpadeo">FALLA TEMPORAL</div>
              </>
            ) : (
              <>
                <div className="sede-pantalla-l1">TURNO A-142</div>
                <div className="sede-pantalla-l2 sede-parpadeo">ESPERA: 1 H 30 MIN</div>
              </>
            )}
          </div>
          <div className="px" style={{ left: 1000, top: 24, width: 5, height: 110, background: "#7a7a7a" }} />
          <div className="px" style={{ left: 1005, top: 28, width: 90, height: 30, background: "#f6c400" }} />
          <div className="px" style={{ left: 1005, top: 58, width: 90, height: 30, background: "#d7261e" }} />
          {[30, 1190].map((x) => (
            <div key={x} className="px" style={{ left: x, top: 120, width: 60, height: 70 }}>
              <div className="px" style={{ left: -5, top: -5, width: 5, height: 5, boxShadow: PLANTA_SH }} />
            </div>
          ))}
          <div className="px" style={{ left: 0, top: 190, width: 1280, height: 32, background: "#cdbb9c" }} />

          {buff && <div className="px" style={{ zIndex: 6, left: 360, top: 118, width: 140, height: 120, background: "radial-gradient(closest-side, rgba(105,219,124,.55), rgba(105,219,124,0))" }} />}
          <div className="px capa" style={{ zIndex: 7, left: LAURA_X, top: 150, width: 80, height: 72, overflow: "hidden" }}>
            <div className="px" style={{ left: -5, top: -5, width: 5, height: 5, boxShadow: lauraSh }} />
          </div>
          <div className="px capa" style={{ left: COLEGA_X, top: 150, width: 80, height: 72, overflow: "hidden" }}>
            <div className="px" style={{ left: -5, top: -5, width: 5, height: 5, boxShadow: colegaSh }} />
          </div>

          {[175, 925].map((x) => <div key={x} className="px sede-cerrada" style={{ left: x }}>CERRADA</div>)}
          {[297, 557, 817, 1077].map((x) => <div key={x} className="px sede-vidrio" style={{ left: x }} />)}
          <div className="px" style={{ left: 100, top: 222, width: 1080, height: 24, background: "#e2b07a", borderTop: "4px solid #f3cd98", boxSizing: "border-box" }} />
          <div className="px" style={{ left: 100, top: 246, width: 1080, height: 54, background: "#a86a3c" }} />
          <div className="px" style={{ left: 100, top: 300, width: 1080, height: 6, background: "#7b4a28" }} />
          {[136, 366, 626, 886].map((x, i) => (
            <div key={x} className="px sede-placa" style={{ left: x, opacity: i === 0 || i === 3 ? 0.55 : 1 }}>VENTANILLA {i + 2}</div>
          ))}
          <div className="px sede-piso" />
          {[[24, 300], [500, 756]].map(([x, w]) => (
            <div key={x}>
              <div className="px" style={{ left: x, top: 418, width: w, height: 22, background: "#2e5c99", borderRadius: 3 }} />
              <div className="px" style={{ left: x, top: 474, width: w, height: 20, background: "#3d73bf" }} />
              <div className="px" style={{ left: x, top: 494, width: w, height: 8, background: "#28508a" }} />
              <div className="px" style={{ left: x + 10, top: 502, width: 10, height: 22, background: "#28508a" }} />
              <div className="px" style={{ left: x + w - 20, top: 502, width: 10, height: 22, background: "#28508a" }} />
            </div>
          ))}
          {SALA.map((o, i) => {
            const caido = s.cae && i === CAIDO;
            const m = caido ? { a: "aburrida" as Cara } : salaAnimo(s.sala, i);
            const sh = spr(`p${i}-${m.a}`, () => persona({ ...o, sentado: true }, m.a));
            return (
              <div key={i} className="px capa" style={caido ? { left: o.x + 4, top: 398, width: 80, height: 100, transform: "rotate(22deg)", transformOrigin: "50% 100%" } : { left: o.x, top: 392, width: 80, height: 100 }}>
                <div className="px" style={{ left: -5, top: -5, width: 5, height: 5, boxShadow: sh }} />
              </div>
            );
          })}

          {c.visitante && (
            <>
              <div className="px" style={{ left: cdnX + 10, top: cdnY + 98, width: 60, height: 12, background: "rgba(0,0,0,.18)", borderRadius: "50%" }} />
              <div className="px capa" style={{ left: cdnX, top: cdnY, width: 80, height: 105 }}>
                <div className="px" style={{ left: -5, top: -5, width: 5, height: 5, boxShadow: spr(`v${caso}-${frame}`, () => espalda(c.visitante!, frame)) }} />
              </div>
            </>
          )}

          {enPower && (
            <>
              <div className="px" style={{ zIndex: 5, left: 0, top: 0, width: 1280, height: 720, opacity: dimOp, background: "radial-gradient(circle at 430px 185px, rgba(10,14,30,0) 90px, rgba(10,14,30,.6) 260px)" }} />
              <div className="px" style={{ zIndex: 6, left: 430 - pilarW / 2, top: 0, width: pilarW, height: 222, background: "linear-gradient(90deg, rgba(255,236,150,0), rgba(255,236,150,.8), rgba(255,236,150,0))" }} />
              {anillos.map((a) => (
                <div key={a.k} className="px" style={{ zIndex: 8, left: a.x, top: a.y, width: a.size, height: a.size, border: `6px solid ${a.color}`, borderRadius: "28%", opacity: a.op, boxSizing: "border-box" }} />
              ))}
              {chispas.map((ch, i) => <div key={i} className="px" style={{ zIndex: 8, left: ch.x, top: ch.y, width: ch.size, height: ch.size, background: ch.color }} />)}
            </>
          )}
          {(enPower || piensa) && (
            <div className="px sede-medidor">
              <span style={{ color: lleno === 10 ? "#e8590c" : "#1d1a1f" }}>{lleno === 10 ? "MÁX" : "CALMA"}</span>
              <span className="sede-segmentos">
                {Array.from({ length: 10 }, (_, k) => (
                  <span key={k} style={{ background: k < lleno ? (lleno === 10 ? "#ffd43b" : "#69db7c") : "#efe6d4" }} />
                ))}
              </span>
            </div>
          )}
          {enPower && tR >= 2450 && <div className="px sede-max" style={{ transform: `translateX(-50%) scale(${pop(tR - 2450)})` }}>¡CALMA AL MÁXIMO!</div>}
          {flashOp > 0 && <div className="px" style={{ zIndex: 10, left: 0, top: 0, width: 1280, height: 720, background: "#fff", opacity: flashOp }} />}
          {globos.map((g) => (
            <div key={g.k} className="px sede-globo" style={{ left: g.x, top: g.y, transform: `scale(${g.esc})` }}>
              <div className="px" style={{ left: -1, top: -1, width: 4, height: 4, boxShadow: g.sh }} />
              <div className="sede-globo-cola" />
            </div>
          ))}
          {s.reloj < 2600 && (
            <div className="px sede-reto" style={{ left: s.reloj < 250 ? Math.round(-340 + (s.reloj / 250) * 364) : 24 }}>
              <div className="sede-reto-k">RETO DEL DÍA</div>
              <div className="sede-reto-t">{c.titulo}</div>
            </div>
          )}
        </div>
      </div>

      <div className="sede-medidor-html">
        <span>{c.medidor}</span>
        <span className="sede-barra" role="meter" aria-valuemin={0} aria-valuemax={100} aria-valuenow={s.animo} aria-label={c.medidor}>
          <span style={{ width: `${s.animo}%`, background: s.animo >= 60 ? "#2f9e44" : s.animo >= 30 ? "#f59f00" : "#e03131" }} />
        </span>
      </div>

      {s.fin ? (
        <section className="sede-fin" aria-labelledby="sede-fin-titulo">
          <h2 id="sede-fin-titulo" ref={finRef} tabIndex={-1}>{c.cierre.titulo}</h2>
          <p className="sede-leccion">{c.cierre.leccion}</p>
          <div className="sede-premio">
            <Estrellas n={nEstrellas} />
            <span className="sede-xp">+{xp} XP</span>
          </div>
          <p className="secundario">{aciertos === c.menus.length ? "Todo a la primera. ¡Crack!" : `${aciertos} de ${c.menus.length} a la primera. Juégalo otra vez para las 3 estrellas.`}</p>
          <ul className="sede-resumen">
            {c.menus.map((m, k) => {
              const bien = m.ops.find((o) => o.ok)!;
              return (
                <li key={k}>
                  <strong>{m.q}</strong>
                  <span className="sede-si">Sí: {bien.label} <em>{bien.fb.replace(/^¡BIEN! · /, "")}</em></span>
                  {s.tried[k].map((i) => (
                    <span key={i} className="sede-no">No: {m.ops[i].label} <em>{m.ops[i].fb.replace(/^ASÍ NO · /, "")}</em></span>
                  ))}
                </li>
              );
            })}
          </ul>
          <p className="sede-fuente">{c.cierre.fuente} Caso ficticio.</p>
          <div className="sede-acciones">
            <button type="button" className="boton boton-principal" onClick={siguiente}>Siguiente caso</button>
            <button type="button" className="boton" onClick={() => dispatch({ tipo: "iniciar", caso })}>Jugar otra vez</button>
            <button type="button" className="boton" onClick={salir}>Elegir caso</button>
          </div>
        </section>
      ) : (
        <div className="sede-abajo">
          {s.ver && <div className={`sede-veredicto ${s.ver.ok ? "ok" : "mal"}`} role="status">{s.ver.fb}</div>}
          {enMenu && p?.t === "menu" && (
            <div className="sede-menu" role="group" aria-label={c.menus[p.m].q}>
              {c.menus[p.m].ops.map((o, i) => {
                const usado = s.tried[p.m].includes(i);
                return (
                  <button
                    key={i}
                    type="button"
                    ref={i === 0 ? primeraOpcion : undefined}
                    className={`sede-opcion${usado ? " usado" : ""}`}
                    disabled={usado}
                    onClick={() => dispatch({ tipo: "elegir", i })}
                  >
                    <span className="sede-cursor" aria-hidden="true" />
                    {o.label}
                  </button>
                );
              })}
            </div>
          )}
          <button
            type="button"
            ref={continuar}
            className="sede-caja"
            onClick={() => dispatch({ tipo: "tocar" })}
            disabled={!enDice}
            aria-label={enDice ? (completo ? "Continuar" : "Mostrar todo el texto") : undefined}
          >
            {quien && <span className="sede-quien" style={{ background: colorQuien }}>{quien}</span>}
            <span className="sede-texto" style={{ fontStyle: italica ? "italic" : "normal" }} aria-live="polite">{texto}</span>
            {completo && <span className="sede-flecha" aria-hidden="true" />}
            {enDice && completo && <span className="sede-pista">Toca para seguir</span>}
          </button>
        </div>
      )}
    </div>
  );
}

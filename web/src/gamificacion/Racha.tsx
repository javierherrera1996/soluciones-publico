import { useEffect, useId, useState, type CSSProperties } from "react";
import { clases } from "../componentes/clases";
import "./gamificacion.css";

type Props = {
  dias: number;
  practicoHoy: boolean;
  /** true justo cuando la racha acaba de subir: la llama crece. */
  crece?: boolean;
  tamano?: "chica" | "grande";
  /** Texto debajo del número (solo en grande). */
  detalle?: string;
};

/** Cuánto crece la llama: 1 a los 0 días, hasta 1,45 a los 30. */
export function escalaRacha(dias: number): number {
  return 1 + Math.min(Math.max(dias, 0), 30) * 0.015;
}

/* La llama es un dibujo hecho con números: tres lenguas (izquierda, centro, derecha) que salen de una base redonda.
   Cada cuadro de la animación mueve las puntas y las dos hendiduras; como todos los cuadros tienen los mismos
   comandos, el navegador puede pasar de uno a otro suavemente (el fuego cambia de forma, no solo se mece). */
type Punto = [number, number];
type Cuadro = { izq: Punto; centro: Punto; der: Punto; hendIzq: Punto; hendDer: Punto };

function lenguas({ izq: [lx, ly], centro: [cx, cy], der: [rx, ry], hendIzq: [ax, ay], hendDer: [bx, by] }: Cuadro) {
  return [
    "M16 38",
    "C8.6 38 4.6 33.4 4.8 27.6",
    `C5 22.6 ${lx - 1.4} ${ly + 5} ${lx} ${ly}`,
    `C${lx + 2.6} ${ly + 3.4} ${ax - 1.2} ${ay - 1.6} ${ax} ${ay}`,
    `C${ax - 0.4} ${ay - 7} ${cx - 3.6} ${cy + 6} ${cx} ${cy}`,
    `C${cx + 3} ${cy + 6} ${bx + 1.4} ${by - 6} ${bx} ${by}`,
    `C${bx + 1.2} ${by - 1.6} ${rx - 2.4} ${ry + 3} ${rx} ${ry}`,
    `C${rx + 1.6} ${ry + 5} 27.4 22.6 27.2 27.6`,
    "C27.4 33.4 23.4 38 16 38Z",
  ].join(" ");
}

/** El centro claro: una gota con la punta que se ladea y se estira. */
function gota([px, py]: Punto) {
  return `M16 37.2 C12.6 37.2 10.8 35 11 32.4 C11.2 29.6 ${px - 2.2} ${py + 4} ${px} ${py} C${px + 2.2} ${py + 4} 20.8 29.6 21 32.4 C21.2 35 19.4 37.2 16 37.2Z`;
}

const CUADROS_FUERA: Cuadro[] = [
  { izq: [7, 14.5], centro: [16, 2.5], der: [25.2, 11.5], hendIzq: [11.2, 21], hendDer: [20.8, 18.5] },
  { izq: [5.8, 12], centro: [14.2, 4], der: [26.2, 14], hendIzq: [10.6, 20], hendDer: [21.4, 20] },
  { izq: [8, 16.5], centro: [17.8, 1.2], der: [24, 9.5], hendIzq: [11.8, 22], hendDer: [20.2, 17.6] },
  { izq: [6.4, 13.4], centro: [15, 3.4], der: [25.8, 12.8], hendIzq: [10.8, 20.6], hendDer: [21, 19.2] },
];
const CUADROS_MEDIO: Cuadro[] = [
  { izq: [8.6, 17.5], centro: [16.6, 7.5], der: [23.6, 15], hendIzq: [12, 23.4], hendDer: [20.2, 21.6] },
  { izq: [9.4, 19.4], centro: [17.6, 6.4], der: [22.8, 13.6], hendIzq: [12.4, 24], hendDer: [19.8, 21] },
  { izq: [7.8, 16], centro: [15.2, 8.4], der: [24.4, 16.4], hendIzq: [11.6, 22.8], hendDer: [20.6, 22.4] },
];
const PUNTAS_GOTA: Punto[] = [[16, 22], [16.8, 20.4], [15.3, 23], [16.4, 21]];

/** Une los cuadros en un ciclo que vuelve al primero, para que no salte al repetirse. */
function ciclo<T>(cuadros: T[], dibujar: (c: T) => string) {
  const todos = [...cuadros, cuadros[0]];
  const pasos = todos.length - 1;
  return {
    values: todos.map(dibujar).join(";"),
    keyTimes: todos.map((_, i) => (i / pasos).toFixed(3)).join(";"),
    keySplines: Array(pasos).fill("0.45 0 0.55 1").join(";"),
  };
}

const FUERA = ciclo(CUADROS_FUERA, lenguas);
const MEDIO = ciclo(CUADROS_MEDIO, lenguas);
const GOTA = ciclo(PUNTAS_GOTA, gota);

/* Las chispas: salen de la llama, suben haciendo una curva y se apagan. [x de salida, deriva, demora, duración] */
const CHISPAS: [number, number, number, number][] = [
  [11, -3, 0, 1.6],
  [20, 3, 0.7, 1.9],
  [15, 1.5, 1.3, 1.4],
  [18, -2, 0.35, 2.2],
];

/** Si el sistema pide menos movimiento, la llama queda quieta (las animaciones SVG no obedecen al CSS). */
function usePideQuietud() {
  const [quieta, setQuieta] = useState(false);
  useEffect(() => {
    if (typeof window === "undefined" || !window.matchMedia) return;
    const consulta = window.matchMedia("(prefers-reduced-motion: reduce)");
    setQuieta(consulta.matches);
    const cambio = () => setQuieta(consulta.matches);
    consulta.addEventListener?.("change", cambio);
    return () => consulta.removeEventListener?.("change", cambio);
  }, []);
  return quieta;
}

/** La llama de la racha (SPEC §7). Siempre va con el número de días en texto: el color nunca va solo. */
export function Racha({ dias, practicoHoy, crece = false, tamano = "chica", detalle }: Props) {
  const id = useId().replace(/:/g, "");
  const quieta = usePideQuietud();
  const apagada = dias === 0;
  const grande = tamano === "grande";
  const lado = grande ? 44 : 22;
  /* Se mueve la grande con racha. Practicó hoy: fuego vivo con chispas. No ha practicado: lento y bajito. */
  const anima = grande && !apagada && !quieta;
  const lento = anima && !practicoHoy ? 2 : 1;
  const chispas = anima && practicoHoy;
  const etiqueta = apagada
    ? "Sin racha"
    : `Racha de ${dias} ${dias === 1 ? "día" : "días"}${practicoHoy ? "" : ", practica hoy para no perderla"}`;

  const forma = (c: typeof FUERA, dur: number) =>
    anima ? (
      <animate
        attributeName="d"
        dur={`${dur * lento}s`}
        repeatCount="indefinite"
        calcMode="spline"
        values={c.values}
        keyTimes={c.keyTimes}
        keySplines={c.keySplines}
      />
    ) : null;

  return (
    <span
      className={clases(
        "racha",
        grande && "racha-grande",
        apagada && "racha-apagada",
        crece && "racha-crece",
        !apagada && grande && (practicoHoy ? "racha-viva" : "racha-tibia"),
      )}
      style={{ "--escala": escalaRacha(dias) } as CSSProperties}
      aria-label={etiqueta}
      role="img"
    >
      {/* Llama fija en los dos temas (color semántico de la racha): naranja y ámbar de la paleta Cielo. */}
      <svg className="racha-llama" width={lado} height={lado * 1.25} viewBox="0 0 32 40" overflow="visible" aria-hidden="true">
        <defs>
          <linearGradient id={`${id}-fuera`} x1="0" y1="1" x2="0" y2="0">
            <stop offset="0" stopColor="#d9620a" />
            <stop offset="0.5" stopColor="#f08c1a" />
            <stop offset="1" stopColor="#f7a948" />
          </linearGradient>
          <linearGradient id={`${id}-medio`} x1="0" y1="1" x2="0" y2="0">
            <stop offset="0" stopColor="#f5a32a" />
            <stop offset="1" stopColor="#ffc94d" />
          </linearGradient>
          <radialGradient id={`${id}-gota`} cx="0.5" cy="0.75" r="0.6">
            <stop offset="0" stopColor="#ffffff" />
            <stop offset="1" stopColor="#ffe7a3" />
          </radialGradient>
          <radialGradient id={`${id}-brillo`}>
            <stop offset="0" stopColor="#f08c1a" stopOpacity="0.5" />
            <stop offset="1" stopColor="#f08c1a" stopOpacity="0" />
          </radialGradient>
        </defs>

        {anima && (
          <ellipse cx="16" cy="28" rx="17" ry="14" fill={`url(#${id}-brillo)`}>
            <animate attributeName="opacity" dur={`${2.2 * lento}s`} repeatCount="indefinite" values="0.7;1;0.6;0.9;0.7" />
          </ellipse>
        )}

        <path d={lenguas(CUADROS_FUERA[0])} fill={`url(#${id}-fuera)`}>
          {forma(FUERA, 1.5)}
        </path>
        <path d={lenguas(CUADROS_MEDIO[0])} fill={`url(#${id}-medio)`}>
          {forma(MEDIO, 1.05)}
        </path>
        <path d={gota(PUNTAS_GOTA[0])} fill={`url(#${id}-gota)`}>
          {forma(GOTA, 0.75)}
        </path>

        {chispas &&
          CHISPAS.map(([x, deriva, demora, dur], i) => (
            <circle key={i} cx={x} cy="16" r="1" fill={i % 2 ? "#ffc94d" : "#f08c1a"} opacity="0">
              <animate attributeName="cy" values="18;4;-4" keyTimes="0;0.6;1" dur={`${dur}s`} begin={`${demora}s`} repeatCount="indefinite" />
              <animate attributeName="cx" values={`${x};${x + deriva};${x - deriva / 2}`} dur={`${dur}s`} begin={`${demora}s`} repeatCount="indefinite" />
              <animate attributeName="opacity" values="0;1;0.8;0" keyTimes="0;0.15;0.6;1" dur={`${dur}s`} begin={`${demora}s`} repeatCount="indefinite" />
              <animate attributeName="r" values="1.1;0.8;0.2" dur={`${dur}s`} begin={`${demora}s`} repeatCount="indefinite" />
            </circle>
          ))}
      </svg>
      {grande ? (
        <span className="racha-texto">
          <span>
            {dias} {dias === 1 ? "día" : "días"}
          </span>
          {detalle && <small>{detalle}</small>}
        </span>
      ) : (
        <span aria-hidden="true">{dias}</span>
      )}
    </span>
  );
}

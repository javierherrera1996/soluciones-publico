import { useEffect, useRef, useState, type CSSProperties, type KeyboardEvent, type PointerEvent, type ReactNode, type RefObject } from "react";
import { PEQUENO, type Simulacion } from "./tipos";
import "./panel.css";

export const numero = (v: number, decimales = 0) =>
  v.toLocaleString("es-CO", { minimumFractionDigits: decimales, maximumFractionDigits: decimales });

/** «23 nov» a partir de «2026-11-23». */
export function fechaCorta(iso: string): string {
  const [a, m, d] = iso.split("-").map(Number);
  return new Date(a, m - 1, d).toLocaleDateString("es-CO", { day: "numeric", month: "short" }).replace(".", "");
}

/** Tabla de los mismos datos, plegada: nada queda solo en la gráfica ni solo en el tooltip. */
export function VerDatos({ titulo, columnas, filas }: { titulo: string; columnas: string[]; filas: ReactNode[][] }) {
  return (
    <details className="datos">
      <summary>Ver los datos</summary>
      <div className="tabla-desplazable">
        <table className="tabla-datos">
          <caption className="g-solo-lector">{titulo}</caption>
          <thead>
            <tr>
              {columnas.map((c, i) => (
                <th key={c} className={i > 0 ? "num" : undefined} scope="col">
                  {c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filas.map((f, i) => (
              <tr key={i}>
                {f.map((celda, j) => (
                  <td key={j} className={j > 0 ? "num" : undefined}>
                    {celda}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

type Columna = { etiqueta: string; valor: number | null; descripcion: string };

/** Columnas de una sola serie. Solo la última lleva su número; las demás, en el tooltip y en la tabla. */
export function Columnas({ columnas }: { columnas: Columna[] }) {
  const max = Math.max(1, ...columnas.map((c) => c.valor ?? 0));
  const ultima = columnas.length - 1;
  return (
    <div>
      <div className="columnas" style={{ "--n": columnas.length } as CSSProperties}>
        {columnas.map((c, i) => (
          <div key={c.etiqueta} className="columna" tabIndex={0} title={c.descripcion} aria-label={c.descripcion}>
            {c.valor === null ? (
              <span className="columna-vacia">{PEQUENO}</span>
            ) : (
              <>
                {i === ultima && <span className="columna-valor">{numero(c.valor)}</span>}
                <span className="columna-barra" style={{ height: `${(c.valor / max) * 100}%` }} />
              </>
            )}
          </div>
        ))}
      </div>
      <div className="columnas-ejes" style={{ "--n": columnas.length } as CSSProperties} aria-hidden="true">
        {columnas.map((c) => (
          <span key={c.etiqueta}>{c.etiqueta}</span>
        ))}
      </div>
    </div>
  );
}

export type FilaBarra = { id: string; etiqueta: ReactNode; valor: number | null; texto: string; grupo?: string };

/** Barras horizontales desde una sola base, con el valor en la punta. `referencia`: línea punteada con nombre. */
export function Barras({
  filas,
  max,
  referencia,
}: {
  filas: FilaBarra[];
  max: number;
  referencia?: { valor: number; nombre: string };
}) {
  let grupoAnterior: string | undefined;
  return (
    <div className="barras">
      {referencia && (
        <p className="barras-referencia-nombre">
          <span aria-hidden="true">┆ </span>
          {referencia.nombre}
        </p>
      )}
      {filas.map((f) => {
        const titulo = f.grupo && f.grupo !== grupoAnterior ? f.grupo : null;
        grupoAnterior = f.grupo;
        return (
          <div key={f.id}>
            {titulo && <p className="barras-grupo">{titulo}</p>}
            <div className="barra-fila">
              <span className="barra-etiqueta">{f.etiqueta}</span>
              <span className="barra-pista">
                {referencia && (
                  <span className="barra-referencia" style={{ left: `calc(${(referencia.valor / max) * 100}% * 0.78)` }} aria-hidden="true" />
                )}
                {f.valor === null ? (
                  <span className="pequeno">{PEQUENO}</span>
                ) : (
                  <>
                    <span className="barra-relleno" style={{ width: `calc(${(f.valor / max) * 100}% * 0.78)` }} />
                    <span className="barra-valor">{f.texto}</span>
                  </>
                )}
              </span>
            </div>
          </div>
        );
      })}
    </div>
  );
}

function useAncho(): [RefObject<HTMLDivElement | null>, number] {
  const ref = useRef<HTMLDivElement>(null);
  const [ancho, setAncho] = useState(640);
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof ResizeObserver === "undefined") return undefined;
    const obs = new ResizeObserver(([e]) => setAncho(Math.max(260, Math.round(e.contentRect.width))));
    obs.observe(el);
    return () => obs.disconnect();
  }, []);
  return [ref, ancho];
}

const SERIES = [
  { clave: "adaptativo", color: "var(--serie-1)" },
  { clave: "orden_fijo", color: "var(--serie-2)" },
] as const;

/**
 * Motor adaptativo contra orden fijo: porcentaje de habilidades que los aprendices sintéticos de verdad dominan,
 * sesión por sesión. Una sola escala (0 a 100 %). Cruz y tooltip con el ratón o con las flechas del teclado.
 */
export function GraficaSimulacion({ simulacion }: { simulacion: Simulacion }) {
  const [ref, ancho] = useAncho();
  const [foco, setFoco] = useState<number | null>(null);
  const alto = 260;
  const m = { izq: 44, der: 16, arr: 12, aba: 40 };
  const curvas = SERIES.map((s) => ({ ...s, e: simulacion.estrategias[s.clave] }));
  const n = curvas[0].e.curva.length - 1;
  const x = (i: number) => m.izq + (i / n) * (ancho - m.izq - m.der);
  const y = (v: number) => m.arr + (1 - v) * (alto - m.arr - m.aba);
  const camino = (puntos: { dominio_real: number }[]) =>
    puntos.map((p, i) => `${i === 0 ? "M" : "L"}${x(i).toFixed(1)},${y(p.dominio_real).toFixed(1)}`).join(" ");
  const pasoX = n > 20 ? 10 : 5;

  const mover = (e: PointerEvent<SVGRectElement>) => {
    const caja = e.currentTarget.getBoundingClientRect();
    const i = Math.round(((e.clientX - caja.left) / caja.width) * n);
    setFoco(Math.min(n, Math.max(0, i)));
  };
  const tecla = (e: KeyboardEvent<SVGSVGElement>) => {
    if (e.key === "ArrowRight") setFoco((f) => Math.min(n, (f ?? -1) + 1));
    else if (e.key === "ArrowLeft") setFoco((f) => Math.max(0, (f ?? n + 1) - 1));
    else if (e.key === "Escape") setFoco(null);
    else return;
    e.preventDefault();
  };

  return (
    <div className="linea" ref={ref}>
      <div className="leyenda" aria-hidden="true">
        {curvas.map((c) => (
          <span key={c.clave}>
            <i style={{ background: c.color }} />
            {c.e.nombre}
          </span>
        ))}
      </div>
      <svg
        width={ancho}
        height={alto}
        role="img"
        aria-label={`Porcentaje de habilidades dominadas por sesión. ${simulacion.conclusion} Usa las flechas para recorrer las sesiones.`}
        tabIndex={0}
        onKeyDown={tecla}
        onBlur={() => setFoco(null)}
      >
        <g className="linea-rejilla">
          {[0, 0.25, 0.5, 0.75, 1].map((v) => (
            <line key={v} x1={m.izq} x2={ancho - m.der} y1={y(v)} y2={y(v)} />
          ))}
        </g>
        <g className="linea-ejes">
          {[0, 0.25, 0.5, 0.75, 1].map((v) => (
            <text key={v} x={m.izq - 8} y={y(v) + 4} textAnchor="end">
              {v * 100} %
            </text>
          ))}
          {Array.from({ length: Math.floor(n / pasoX) + 1 }, (_, k) => k * pasoX).map((s) => (
            <text key={s} x={x(s)} y={alto - m.aba + 18} textAnchor="middle">
              {s}
            </text>
          ))}
          <text x={(m.izq + ancho - m.der) / 2} y={alto - 4} textAnchor="middle">
            Sesiones de práctica
          </text>
        </g>
        {curvas.map((c) => (
          <path key={c.clave} className="linea-serie" d={camino(c.e.curva)} style={{ stroke: c.color }} />
        ))}
        {curvas.map((c) => (
          <circle key={c.clave} className="linea-punto" cx={x(n)} cy={y(c.e.curva[n].dominio_real)} r={4} style={{ fill: c.color }} />
        ))}
        {foco !== null && (
          <g>
            <line className="linea-cruz" x1={x(foco)} x2={x(foco)} y1={m.arr} y2={alto - m.aba} />
            {curvas.map((c) => (
              <circle key={c.clave} className="linea-punto" cx={x(foco)} cy={y(c.e.curva[foco].dominio_real)} r={5} style={{ fill: c.color }} />
            ))}
          </g>
        )}
        <rect
          x={m.izq}
          y={m.arr}
          width={Math.max(ancho - m.izq - m.der, 0)}
          height={alto - m.arr - m.aba}
          fill="transparent"
          onPointerMove={mover}
          onPointerLeave={() => setFoco(null)}
        />
      </svg>
      {foco !== null && (
        <div
          className="tooltip"
          role="status"
          style={{ left: Math.min(x(foco) + 12, ancho - 170), top: 28 }}
        >
          <strong>Sesión {foco}</strong>
          {curvas.map((c) => (
            <div key={c.clave}>
              <i style={{ background: c.color }} />
              <strong>{numero(c.e.curva[foco].dominio_real * 100)} %</strong> {c.e.nombre}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

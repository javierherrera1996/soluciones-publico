// Gráficas del panel de impacto, hechas a mano (HTML/CSS y un SVG). No usamos librería: son tres formas simples
// (barras, líneas y columnas) y una librería de gráficas pesaría más que el panel entero.
// Colores validados con la guía de dataviz (scripts/validate_palette.js): las rondas son una rampa ordinal de un solo
// azul (de claro a oscuro); con y sin invitación son dos categorías (morado y azul) que pasan la prueba de daltonismo.
// El color nunca va solo: siempre hay leyenda, nombres y la tabla con los mismos datos.
import {
  useEffect,
  useRef,
  useState,
  type HTMLAttributes,
  type KeyboardEvent,
  type PointerEvent,
} from "react";
import { MEDIDAS, NOMBRE_RONDA, RONDAS, entero, puntos, topeRedondo, valorMedida } from "./formato";
import type { Bloque, ComparacionRonda, Distribucion, GrupoIndices, Medida, Ronda } from "./tipos";

export const COLOR_RONDA: Record<Ronda, string> = {
  base: "var(--grafica-ronda-1)",
  semana4: "var(--grafica-ronda-2)",
  semana8: "var(--grafica-ronda-3)",
};
export const COLOR_CON_INVITACION = "var(--grafica-con)";
export const COLOR_SIN_INVITACION = "var(--grafica-sin)";
const SUPERFICIE = "var(--grafica-superficie)";

export const TEXTO_PEQUENO = "Grupo pequeño (menos de 10 personas)";

// --- Ayuda emergente: una por gráfica, con mouse o con las flechas del teclado ---------------------------------

export type FilaPunta = { nombre: string; valor: string; color?: string; forma?: "linea" | "cuadro" };
export type ContenidoPunta = { titulo: string; filas: FilaPunta[] };

function textoPunta(c: ContenidoPunta): string {
  return [c.titulo, ...c.filas.map((f) => `${f.nombre}: ${f.valor}`)].join(". ");
}

/**
 * Ayuda emergente de una gráfica. Cada marca lleva `marca(i)`; la gráfica entera es una sola parada del tabulador
 * y las flechas recorren las marcas, así el teclado ve lo mismo que el mouse.
 */
function usePuntas(contenidos: ContenidoPunta[], etiqueta: string) {
  const caja = useRef<HTMLDivElement>(null);
  const [activa, setActiva] = useState<{ i: number; x: number; y: number } | null>(null);

  function mostrar(i: number, cliente?: { x: number; y: number }) {
    const base = caja.current?.getBoundingClientRect();
    if (!base) return;
    if (cliente) {
      setActiva({ i, x: cliente.x - base.left, y: cliente.y - base.top });
      return;
    }
    const r = caja.current?.querySelector(`[data-punta="${i}"]`)?.getBoundingClientRect();
    setActiva({ i, x: r ? r.left + r.width / 2 - base.left : base.width / 2, y: r ? r.top - base.top : 0 });
  }

  function teclas(e: KeyboardEvent) {
    const ultimo = contenidos.length - 1;
    if (ultimo < 0) return;
    const actual = activa?.i ?? -1;
    const destino: Record<string, number> = {
      ArrowRight: Math.min(actual + 1, ultimo),
      ArrowDown: Math.min(actual + 1, ultimo),
      ArrowLeft: Math.max(actual - 1, 0),
      ArrowUp: Math.max(actual - 1, 0),
      Home: 0,
      End: ultimo,
    };
    if (e.key === "Escape") {
      setActiva(null);
      return;
    }
    if (e.key in destino) {
      e.preventDefault();
      mostrar(destino[e.key]);
    }
  }

  const contenedor: HTMLAttributes<HTMLDivElement> & { ref: typeof caja } = {
    ref: caja,
    tabIndex: 0,
    role: "group",
    "aria-label": `${etiqueta}. Usa las flechas para recorrer los valores.`,
    onKeyDown: teclas,
    onBlur: () => setActiva(null),
  };

  const marca = (i: number) => ({
    "data-punta": i,
    onPointerMove: (e: PointerEvent) => mostrar(i, { x: e.clientX, y: e.clientY }),
    onPointerLeave: () => setActiva(null),
  });

  const contenido = activa ? contenidos[activa.i] : undefined;
  const ancho = caja.current?.clientWidth ?? 0;
  const punta = (
    <div
      className="punta"
      role="status"
      hidden={!contenido}
      style={activa ? { left: Math.min(Math.max(activa.x, 90), Math.max(ancho - 90, 90)), top: activa.y } : undefined}
    >
      {contenido && (
        <>
          <p className="punta-titulo">{contenido.titulo}</p>
          {contenido.filas.map((f) => (
            <p key={f.nombre} className="punta-fila">
              {f.color && <span className={`clave clave-${f.forma ?? "cuadro"}`} style={{ background: f.color }} />}
              <strong>{f.valor}</strong>
              <span className="punta-nombre">{f.nombre}</span>
            </p>
          ))}
          <span className="solo-lector">{textoPunta(contenido)}</span>
        </>
      )}
    </div>
  );
  return { contenedor, marca, punta, activa: activa?.i ?? null };
}

/** Ancho del contenedor, para dibujar el SVG a su tamaño real (texto nítido a 390 px y a 1280 px). */
function useAncho(inicial = 640) {
  const ref = useRef<HTMLDivElement>(null);
  const [ancho, setAncho] = useState(inicial);
  useEffect(() => {
    const nodo = ref.current;
    if (!nodo || typeof ResizeObserver === "undefined") return;
    const observador = new ResizeObserver(([entrada]) => {
      const nuevo = Math.round(entrada.contentRect.width);
      if (nuevo > 0) setAncho(nuevo);
    });
    observador.observe(nodo);
    return () => observador.disconnect();
  }, []);
  return { ref, ancho };
}

// --- Leyenda -------------------------------------------------------------------------------------------------

export function Leyenda({ items }: { items: Array<{ nombre: string; color: string; forma?: "linea" | "cuadro" }> }) {
  return (
    <ul className="leyenda">
      {items.map((it) => (
        <li key={it.nombre}>
          <span className={`clave clave-${it.forma ?? "cuadro"}`} style={{ background: it.color }} aria-hidden="true" />
          {it.nombre}
        </li>
      ))}
    </ul>
  );
}

export const LEYENDA_RONDAS = RONDAS.map((r) => ({ nombre: NOMBRE_RONDA[r], color: COLOR_RONDA[r] }));

// --- Escala --------------------------------------------------------------------------------------------------

/** Escala de 0 (o del valor más negativo) a un tope redondo, en puntos de 100. */
function escala(valores: number[]) {
  const enPuntos = valores.map((v) => v * 100);
  const alto = topeRedondo(Math.max(0, ...enPuntos));
  const bajo = Math.min(0, ...enPuntos) < 0 ? -topeRedondo(-Math.min(0, ...enPuntos)) : 0;
  const pos = (v: number) => ((v * 100 - bajo) / (alto - bajo)) * 100;
  const marcas = bajo < 0 ? [bajo, 0, alto] : [0, alto / 2, alto];
  return { pos, marcas, cero: pos(0) };
}

// --- Barras por entidad y ronda ------------------------------------------------------------------------------

function valorDe(bloque: Bloque | undefined, medida: Medida): number | null {
  return bloque && !bloque.pequeno ? bloque.valores[medida] : null;
}

/** Una fila por grupo (todas las entidades y cada una), con una barra por ronda. El número va en la de la semana 8. */
export function BarrasPorEntidad({ grupos, medida }: { grupos: GrupoIndices[]; medida: Medida }) {
  const nombre = MEDIDAS[medida].nombre;
  const contenidos: ContenidoPunta[] = grupos.map((g) => ({
    titulo: g.nombre,
    filas: RONDAS.map((r) => {
      const b = g.rondas.find((x) => x.ronda === r);
      return {
        nombre: NOMBRE_RONDA[r],
        valor: b && !b.pequeno ? `${valorMedida(medida, b.valores[medida])} · ${entero(b.n)} personas` : "grupo pequeño",
        color: COLOR_RONDA[r],
      };
    }),
  }));
  const { contenedor, marca, punta, activa } = usePuntas(contenidos, `${nombre} por entidad y ronda`);
  const todos = grupos.flatMap((g) => g.rondas.map((b) => valorDe(b, medida))).filter((v): v is number => v !== null);
  const { pos, marcas, cero } = escala(todos);

  return (
    <div className="grafica" {...contenedor}>
      <div className="barras-eje" aria-hidden="true">
        {marcas.map((m) => (
          <span key={m} style={{ left: `${pos(m / 100)}%` }}>
            {entero(m)}
          </span>
        ))}
      </div>
      {grupos.map((g, i) => {
        const pequeno = g.rondas.every((b) => b.pequeno);
        const n = g.rondas.find((b) => !b.pequeno)?.n;
        return (
          <div key={g.id} className={`barras-fila${activa === i ? " activa" : ""}`} {...marca(i)}>
            <p className="barras-nombre">
              {g.nombre}
              {n !== undefined && n !== null && <span className="secundario"> · {entero(n)} personas</span>}
            </p>
            {pequeno ? (
              <p className="pequeno">{TEXTO_PEQUENO}</p>
            ) : (
              <div className="barras-pista" aria-hidden="true">
                {marcas.map((m) => (
                  <span key={m} className={`rejilla${m === 0 ? " rejilla-cero" : ""}`} style={{ left: `${pos(m / 100)}%` }} />
                ))}
                {RONDAS.map((r) => {
                  const v = valorDe(
                    g.rondas.find((b) => b.ronda === r),
                    medida,
                  );
                  if (v === null) return <span key={r} className="barras-vacia" />;
                  const fin = pos(v);
                  const izquierda = Math.min(cero, fin);
                  return (
                    <span key={r} className="barras-carril">
                      <span
                        className={`barras-barra${v < 0 ? " negativa" : ""}`}
                        style={{ left: `${izquierda}%`, width: `${Math.max(Math.abs(fin - cero), 0.6)}%`, background: COLOR_RONDA[r] }}
                      />
                      {r === "semana8" && (
                        <span className="barras-valor" style={{ left: `calc(${Math.max(fin, cero)}% + 6px)` }}>
                          {puntos(v)}
                        </span>
                      )}
                    </span>
                  );
                })}
              </div>
            )}
          </div>
        );
      })}
      {punta}
    </div>
  );
}

// --- Líneas: con invitación y sin invitación -----------------------------------------------------------------

const ALTO_LINEAS = 220;
const MARGEN = { arriba: 16, abajo: 30, izquierda: 40, derecha: 52 };

function pasoRedondo(rango: number): number {
  for (const paso of [1, 2, 5, 10, 20, 25, 50]) if (rango / paso <= 5) return paso;
  return 100;
}

export const SERIES_SORTEO = [
  { clave: "z1", nombre: "Con invitación", color: COLOR_CON_INVITACION },
  { clave: "z0", nombre: "Sin invitación", color: COLOR_SIN_INVITACION },
] as const;

/** Promedio de la medida en cada ronda, para quienes el sorteo invitó a practicar y para quienes no. */
export function LineasSorteo({ comparacion, medida }: { comparacion: ComparacionRonda[]; medida: Medida }) {
  const { ref, ancho } = useAncho();
  const nombre = MEDIDAS[medida].nombre;
  const esPractica = medida === "practica";
  const factor = esPractica ? 1 : 100;
  const filas = RONDAS.map((r) => comparacion.find((c) => c.ronda === r));
  const serie = (clave: "z1" | "z0") => filas.map((c) => (c ? valorDe(c[clave], medida) : null));
  const datos = { z1: serie("z1"), z0: serie("z0") };
  const presentes = [...datos.z1, ...datos.z0].filter((v): v is number => v !== null).map((v) => v * factor);

  const contenidos: ContenidoPunta[] = RONDAS.map((r, i) => ({
    titulo: NOMBRE_RONDA[r],
    filas: SERIES_SORTEO.map((s) => {
      const b = filas[i]?.[s.clave];
      return {
        nombre: s.nombre,
        valor: b && !b.pequeno ? `${valorMedida(medida, b.valores[medida])} · ${entero(b.n)} personas` : "grupo pequeño",
        color: s.color,
        forma: "linea" as const,
      };
    }),
  }));
  const { contenedor, marca, punta, activa } = usePuntas(contenidos, `${nombre}: con invitación y sin invitación`);

  if (presentes.length === 0) {
    return <p className="pequeno">Con menos de 10 personas de cada lado del sorteo, no mostramos esta comparación.</p>;
  }

  const minimo = Math.min(...presentes);
  const maximo = Math.max(...presentes);
  const holgura = Math.max((maximo - minimo) * 0.15, esPractica ? 2 : 2);
  const paso = pasoRedondo(maximo - minimo + 2 * holgura);
  const bajo = Math.max(esPractica ? 0 : -100, Math.floor((minimo - holgura) / paso) * paso);
  const alto = Math.ceil((maximo + holgura) / paso) * paso;
  const marcas: number[] = [];
  for (let m = bajo; m <= alto + 1e-9; m += paso) marcas.push(Math.round(m * 10) / 10);

  const anchoPlot = Math.max(ancho - MARGEN.izquierda - MARGEN.derecha, 120);
  const altoPlot = ALTO_LINEAS - MARGEN.arriba - MARGEN.abajo;
  const x = (i: number) => MARGEN.izquierda + (anchoPlot * i) / (RONDAS.length - 1);
  const y = (v: number) => MARGEN.arriba + altoPlot * (1 - (v * factor - bajo) / (alto - bajo));

  const trazo = (valores: (number | null)[]) => {
    let d = "";
    let abierto = false;
    valores.forEach((v, i) => {
      if (v === null) {
        abierto = false;
        return;
      }
      d += `${abierto ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`;
      abierto = true;
    });
    return d;
  };

  // Valores al final de cada línea, solo si no se tocan; si se tocan, quedan la leyenda, la ayuda y la tabla.
  const finales = SERIES_SORTEO.map((s) => ({ ...s, v: datos[s.clave][RONDAS.length - 1] }));
  const separados =
    finales.every((f) => f.v !== null) && Math.abs(y(finales[0].v as number) - y(finales[1].v as number)) >= 16;

  return (
    <div className="grafica" {...contenedor}>
      <Leyenda items={SERIES_SORTEO.map((s) => ({ nombre: s.nombre, color: s.color, forma: "linea" }))} />
      <div ref={ref} className="lineas">
        <svg width={ancho} height={ALTO_LINEAS} role="img" aria-label={`${nombre} por ronda, con y sin invitación`}>
          {marcas.map((m) => (
            <g key={m}>
              <line
                className="rejilla-svg"
                x1={MARGEN.izquierda}
                x2={MARGEN.izquierda + anchoPlot}
                y1={y(m / factor)}
                y2={y(m / factor)}
              />
              <text className="eje-texto" x={MARGEN.izquierda - 8} y={y(m / factor) + 4} textAnchor="end">
                {entero(m)}
              </text>
            </g>
          ))}
          {RONDAS.map((r, i) => (
            <text key={r} className="eje-texto" x={x(i)} y={ALTO_LINEAS - 8} textAnchor={i === 0 ? "start" : i === 2 ? "end" : "middle"}>
              {NOMBRE_RONDA[r]}
            </text>
          ))}
          {activa !== null && (
            <line className="cruz" x1={x(activa)} x2={x(activa)} y1={MARGEN.arriba} y2={MARGEN.arriba + altoPlot} />
          )}
          {SERIES_SORTEO.map((s) => (
            <g key={s.clave}>
              <path d={trazo(datos[s.clave])} fill="none" style={{ stroke: s.color }} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
              {datos[s.clave].map((v, i) =>
                v === null ? null : (
                  <circle key={i} cx={x(i)} cy={y(v)} r={activa === i ? 6 : 4.5} style={{ fill: s.color, stroke: SUPERFICIE }} strokeWidth={2} />
                ),
              )}
            </g>
          ))}
          {separados &&
            finales.map((f) => (
              <text key={f.clave} className="valor-texto" x={x(RONDAS.length - 1) + 10} y={y(f.v as number) + 5}>
                {esPractica ? entero(f.v as number) : puntos(f.v as number)}
              </text>
            ))}
          {RONDAS.map((r, i) => {
            const mitad = anchoPlot / (RONDAS.length - 1) / 2;
            return (
              <rect
                key={r}
                {...marca(i)}
                x={Math.max(x(i) - mitad, 0)}
                width={mitad * 2}
                y={0}
                height={ALTO_LINEAS}
                fill="transparent"
              />
            );
          })}
        </svg>
      </div>
      {punta}
    </div>
  );
}

// --- Columnas: cómo decidieron (al entrar y en la semana 8) ---------------------------------------------------

const RONDAS_HISTOGRAMA: readonly Ronda[] = ["base", "semana8"];

/** Porcentaje de personas que eligió cada número de fichas (0 a 10), al entrar y en la semana 8. */
export function Histograma({ titulo, campo, distribuciones }: { titulo: string; campo: string; distribuciones: Distribucion[] }) {
  const por = Object.fromEntries(RONDAS_HISTOGRAMA.map((r) => [r, distribuciones.find((d) => d.ronda === r)])) as Record<
    Ronda,
    Distribucion | undefined
  >;
  const porcentaje = (d: Distribucion | undefined, v: number) =>
    d && d.conteos && d.n ? (d.conteos[v] / d.n) * 100 : null;
  const fichas = Array.from({ length: 11 }, (_, v) => v);
  const contenidos: ContenidoPunta[] = fichas.map((v) => ({
    titulo: `${v} ${v === 1 ? "ficha" : "fichas"}`,
    filas: RONDAS_HISTOGRAMA.map((r) => {
      const d = por[r];
      const p = porcentaje(d, v);
      return {
        nombre: NOMBRE_RONDA[r],
        valor: p === null || !d?.conteos ? "grupo pequeño" : `${entero(p)} % · ${entero(d.conteos[v])} personas`,
        color: COLOR_RONDA[r],
      };
    }),
  }));
  const { contenedor, marca, punta, activa } = usePuntas(contenidos, `${titulo}, ${campo}`);
  const todos = fichas.flatMap((v) => RONDAS_HISTOGRAMA.map((r) => porcentaje(por[r], v) ?? 0));
  const tope = topeRedondo(Math.max(...todos, 1));
  const pequeno = RONDAS_HISTOGRAMA.some((r) => !por[r] || por[r]?.pequeno);

  return (
    <figure className="histograma">
      <figcaption>
        <strong>{titulo}</strong> · {campo}
      </figcaption>
      {pequeno ? (
        <p className="pequeno">{TEXTO_PEQUENO}</p>
      ) : (
        <div className="grafica" {...contenedor}>
          <div className="histograma-area">
            <span className="histograma-tope" aria-hidden="true">
              {entero(tope)} %
            </span>
            <span className="rejilla-h" style={{ bottom: "100%" }} aria-hidden="true" />
            <span className="rejilla-h" style={{ bottom: "50%" }} aria-hidden="true" />
            {fichas.map((v) => (
              <div key={v} className={`histograma-par${activa === v ? " activa" : ""}`} {...marca(v)}>
                {RONDAS_HISTOGRAMA.map((r) => (
                  <span
                    key={r}
                    className="histograma-columna"
                    style={{ height: `${((porcentaje(por[r], v) ?? 0) / tope) * 100}%`, background: COLOR_RONDA[r] }}
                  />
                ))}
              </div>
            ))}
          </div>
          <div className="histograma-x" aria-hidden="true">
            {fichas.map((v) => (
              <span key={v}>{v}</span>
            ))}
          </div>
          {punta}
        </div>
      )}
    </figure>
  );
}

// --- Intervalo de confianza en una tarjeta -------------------------------------------------------------------

/** El efecto y su intervalo sobre una recta, con el cero marcado («sin efecto»). Los números van en la frase. */
export function Intervalo({ valor, bajo, alto }: { valor: number; bajo: number; alto: number }) {
  const minimo = Math.min(bajo, 0);
  const maximo = Math.max(alto, 0);
  const holgura = (maximo - minimo) * 0.12 || 1;
  const pos = (v: number) => ((v - (minimo - holgura)) / (maximo - minimo + 2 * holgura)) * 100;
  return (
    <div className="intervalo" aria-hidden="true">
      <span className="intervalo-cero" style={{ left: `${pos(0)}%` }} />
      <span className="intervalo-cero-texto" style={{ left: `${pos(0)}%` }}>
        Sin efecto
      </span>
      <span className="intervalo-rango" style={{ left: `${pos(bajo)}%`, width: `${pos(alto) - pos(bajo)}%` }} />
      <span className="intervalo-punto" style={{ left: `${pos(valor)}%` }} />
    </div>
  );
}

/** Dos barras con la práctica de cada lado del sorteo (veces por persona). */
export function BarrasPractica({ z1, z0 }: { z1: number; z0: number }) {
  const tope = topeRedondo(Math.max(z1, z0, 1));
  const filas = [
    { ...SERIES_SORTEO[0], v: z1 },
    { ...SERIES_SORTEO[1], v: z0 },
  ];
  return (
    <ul className="practica-barras">
      {filas.map((f) => (
        <li key={f.clave}>
          <span className="practica-nombre">{f.nombre}</span>
          <span className="practica-pista">
            <span className="practica-barra" style={{ width: `${(f.v / tope) * 100}%`, background: f.color }} />
            <span className="practica-valor">{valorMedida("practica", f.v)}</span>
          </span>
        </li>
      ))}
    </ul>
  );
}

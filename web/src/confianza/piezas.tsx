// Piezas de los juegos de confianza: fichas que se tocan o se arrastran entre dos bandejas, un contador que sube
// y la etiqueta de con quién se jugó. Todo funciona con teclado: las fichas son decoración y los botones − / +
// hacen lo mismo.
import { useEffect, useRef, useState, type PointerEvent as EventoPuntero, type ReactNode } from "react";
import { Pill } from "../componentes/Pill";
import { clases } from "../componentes/clases";
import { FICHAS, fichas } from "./reglas";
import type { Contraparte } from "./tipos";

/** true si la persona pidió menos movimiento (o si el navegador no sabe decirlo, como en las pruebas). */
export function menosMovimiento(): boolean {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") return true;
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

type Lado = "mia" | "otra";

type Arrastre = { desde: Lado; x0: number; y0: number; x: number; y: number; movio: boolean };

type PropsRepartidor = {
  /** Fichas que van al lado «otra». */
  valor: number;
  alCambiar: (valor: number) => void;
  /** Nombre del grupo para lectores de pantalla, p. ej. «Reparto de tus 10 fichas». */
  nombre: string;
  etiquetaMia: string;
  etiquetaOtra: string;
  /** Texto de los botones: «Una ficha más para tu colega». */
  accionMas: string;
  accionMenos: string;
  tonoOtra?: "azul" | "morado" | "naranja";
  /** Algo que se muestra bajo la bandeja «otra» (p. ej. cómo se triplica). */
  debajoOtra?: ReactNode;
  deshabilitado?: boolean;
};

/**
 * Dos bandejas con 10 huecos. Tocar una ficha la pasa a la otra bandeja; tocar un hueco vacío trae una.
 * También se puede arrastrar una ficha de una bandeja a la otra. Los botones − / + hacen lo mismo con teclado.
 */
export function Repartidor({
  valor,
  alCambiar,
  nombre,
  etiquetaMia,
  etiquetaOtra,
  accionMas,
  accionMenos,
  tonoOtra = "azul",
  debajoOtra,
  deshabilitado = false,
}: PropsRepartidor) {
  const [arrastre, setArrastre] = useState<Arrastre | null>(null);
  const mias = FICHAS - valor;

  const mover = (hacia: Lado) => {
    if (deshabilitado) return;
    if (hacia === "otra" && valor < FICHAS) alCambiar(valor + 1);
    if (hacia === "mia" && valor > 0) alCambiar(valor - 1);
  };

  const ladoBajo = (x: number, y: number): Lado | null => {
    const el = typeof document.elementFromPoint === "function" ? document.elementFromPoint(x, y) : null;
    const bandeja = el?.closest<HTMLElement>("[data-bandeja]")?.dataset.bandeja;
    return bandeja === "mia" || bandeja === "otra" ? bandeja : null;
  };

  const alBajar = (e: EventoPuntero<HTMLDivElement>) => {
    if (deshabilitado || e.button > 0) return;
    const objetivo = e.target as HTMLElement;
    const lado = objetivo.closest<HTMLElement>("[data-bandeja]")?.dataset.bandeja as Lado | undefined;
    if (!lado) return;
    if (objetivo.closest("[data-ficha]")) {
      e.currentTarget.setPointerCapture?.(e.pointerId);
      setArrastre({ desde: lado, x0: e.clientX, y0: e.clientY, x: e.clientX, y: e.clientY, movio: false });
    } else if (objetivo.closest("[data-hueco]")) {
      mover(lado); // un hueco vacío trae una ficha a esa bandeja
    }
  };

  const alMover = (e: EventoPuntero<HTMLDivElement>) => {
    if (!arrastre) return;
    const movio = arrastre.movio || Math.hypot(e.clientX - arrastre.x0, e.clientY - arrastre.y0) > 8;
    setArrastre({ ...arrastre, x: e.clientX, y: e.clientY, movio });
  };

  const alSoltar = (e: EventoPuntero<HTMLDivElement>) => {
    if (!arrastre) return;
    const { desde, movio } = arrastre;
    setArrastre(null);
    const otra: Lado = desde === "mia" ? "otra" : "mia";
    if (!movio) return mover(otra); // tocar una ficha la pasa al otro lado
    if (ladoBajo(e.clientX, e.clientY) === otra) mover(otra);
  };

  const bandeja = (lado: Lado, cuantas: number, etiqueta: string) => (
    <div
      className={clases("bandeja", `bandeja-${lado}`, lado === "otra" && `bandeja-${tonoOtra}`)}
      data-bandeja={lado}
    >
      <p className="bandeja-titulo">
        <span>{etiqueta}</span>
        <strong className="bandeja-cuenta">{cuantas}</strong>
      </p>
      <div className="bandeja-huecos" aria-hidden="true">
        {Array.from({ length: FICHAS }, (_, i) =>
          i < cuantas ? (
            <span
              key={`f-${i}`}
              data-ficha=""
              className={clases("ficha", arrastre?.desde === lado && i === cuantas - 1 && "ficha-levantada")}
              style={{ animationDelay: `${Math.min(i, 9) * 18}ms` }}
            />
          ) : (
            <span key={`h-${i}`} data-hueco="" className="hueco" />
          ),
        )}
      </div>
      {lado === "otra" && debajoOtra}
    </div>
  );

  return (
    <div
      className={clases("repartidor", deshabilitado && "repartidor-quieto")}
      role="group"
      aria-label={nombre}
      onPointerDown={alBajar}
      onPointerMove={alMover}
      onPointerUp={alSoltar}
      onPointerCancel={() => setArrastre(null)}
    >
      {bandeja("mia", mias, etiquetaMia)}
      <div className="repartidor-controles">
        <button
          type="button"
          className="control-ficha"
          aria-label={accionMenos}
          onClick={() => mover("mia")}
          disabled={deshabilitado || valor === 0}
        >
          −
        </button>
        <output className="repartidor-valor" aria-live="polite">
          {etiquetaOtra}: {fichas(valor)}
        </output>
        <button
          type="button"
          className="control-ficha"
          aria-label={accionMas}
          onClick={() => mover("otra")}
          disabled={deshabilitado || valor === FICHAS}
        >
          +
        </button>
      </div>
      {bandeja("otra", valor, etiquetaOtra)}
      {arrastre?.movio && (
        <span className="ficha ficha-fantasma" style={{ left: arrastre.x, top: arrastre.y }} aria-hidden="true" />
      )}
    </div>
  );
}

/** Fichas pequeñas que aparecen una tras otra (p. ej. lo que llega triplicado). */
export function FilaFichas({ cuantas, clase }: { cuantas: number; clase?: string }) {
  return (
    <span className={clases("fila-fichas", clase)} aria-hidden="true">
      {Array.from({ length: cuantas }, (_, i) => (
        <span key={i} className="ficha ficha-mini" style={{ animationDelay: `${i * 35}ms` }} />
      ))}
    </span>
  );
}

/** Un número que sube de 0 al valor. Con menos movimiento (o en pruebas) muestra el valor de una vez. */
export function ContadorAnimado({ valor, duracion = 900 }: { valor: number; duracion?: number }) {
  const [mostrado, setMostrado] = useState(() => (menosMovimiento() ? valor : 0));
  const inicio = useRef<number | null>(null);

  useEffect(() => {
    if (menosMovimiento() || typeof requestAnimationFrame !== "function") {
      setMostrado(valor);
      return;
    }
    inicio.current = null;
    let cuadro = 0;
    const paso = (t: number) => {
      inicio.current ??= t;
      const avance = Math.min(1, (t - inicio.current) / duracion);
      setMostrado(Math.round(valor * (1 - (1 - avance) ** 3)));
      if (avance < 1) cuadro = requestAnimationFrame(paso);
    };
    cuadro = requestAnimationFrame(paso);
    return () => cancelAnimationFrame(cuadro);
  }, [valor, duracion]);

  return (
    <>
      <span aria-hidden="true">{mostrado}</span>
      <span className="conf-lector">{valor}</span>
    </>
  );
}

const CONTRAPARTE: Record<Contraparte, { texto: string; color: "azul" | "morado" | "naranja" }> = {
  colega: { texto: "Con un colega", color: "azul" },
  sintetico: { texto: "Con jugadores sintéticos", color: "morado" },
  mixto: { texto: "Con colegas y sintéticos", color: "naranja" },
};

/** Con quién se jugó, siempre dicho en texto (si fue sintético, se dice). */
export function PillContraparte({ contraparte }: { contraparte: Contraparte }) {
  const { texto, color } = CONTRAPARTE[contraparte];
  return <Pill color={color}>{texto}</Pill>;
}

import type { CSSProperties } from "react";
import "./esqueleto.css";

export type FormaEsqueleto = "tarjetas" | "lista" | "tabla" | "heroe";

type Props = {
  /** Lo que se está cargando, para el lector de pantalla («Cargando tu progreso…»). No se ve. */
  texto?: string;
  forma?: FormaEsqueleto;
  /** Cuántos bloques (tarjetas, filas o renglones). */
  cuantos?: number;
  className?: string;
};

/**
 * Esqueleto de carga («Skeleton»): la silueta gris de lo que viene, en lugar de «Cargando…». La primera carga en
 * Vercel tarda de 6 a 15 s y así la pantalla no se ve vacía. Con «reducir movimiento», sin el brillo animado.
 * `role="status"` con el texto oculto: el lector anuncia qué se está cargando.
 */
export function Esqueleto({ texto = "Cargando…", forma = "tarjetas", cuantos = 3, className }: Props) {
  const bloques = Array.from({ length: Math.max(1, cuantos) }, (_, i) => i);
  return (
    <div className={["esqueleto", `esqueleto--${forma}`, className].filter(Boolean).join(" ")} role="status" aria-live="polite" aria-busy="true">
      <span className="esqueleto-lector">{texto}</span>
      {forma === "heroe" && (
        <div className="esqueleto-tarjeta esqueleto-tarjeta--heroe" aria-hidden="true">
          <span className="esqueleto-linea" style={{ width: "30%" } as CSSProperties} />
          <span className="esqueleto-linea esqueleto-linea--titulo" style={{ width: "70%" }} />
          <span className="esqueleto-linea" style={{ width: "55%" }} />
          <span className="esqueleto-boton" />
        </div>
      )}
      {forma === "tarjetas" && (
        <div className="esqueleto-rejilla" aria-hidden="true">
          {bloques.map((i) => (
            <div key={i} className="esqueleto-tarjeta">
              <span className="esqueleto-circulo" />
              <span className="esqueleto-linea esqueleto-linea--titulo" style={{ width: `${60 + ((i * 17) % 30)}%` }} />
              <span className="esqueleto-linea" style={{ width: "90%" }} />
              <span className="esqueleto-linea" style={{ width: `${50 + ((i * 23) % 35)}%` }} />
            </div>
          ))}
        </div>
      )}
      {forma === "lista" && (
        <ul className="esqueleto-lista" aria-hidden="true">
          {bloques.map((i) => (
            <li key={i}>
              <span className="esqueleto-circulo" />
              <span className="esqueleto-linea" style={{ width: `${55 + ((i * 19) % 35)}%` }} />
            </li>
          ))}
        </ul>
      )}
      {forma === "tabla" && (
        <div className="esqueleto-tabla" aria-hidden="true">
          <span className="esqueleto-linea esqueleto-linea--titulo" style={{ width: "40%" }} />
          {bloques.map((i) => (
            <div key={i} className="esqueleto-fila">
              <span className="esqueleto-linea" />
              <span className="esqueleto-linea" />
              <span className="esqueleto-linea" />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

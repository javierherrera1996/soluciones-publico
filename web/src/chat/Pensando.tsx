import { useEffect, useState } from "react";
import "./pensando.css";

export const PASOS_PENSANDO = ["Buscando en el Manual…", "Verificando las citas…", "Escribiendo la respuesta…"] as const;
const CADA_MS = 1600;

/**
 * Estado de «pensando» («Thinking State») mientras la IA responde: tres pasos que avanzan solos. El lector oye el
 * paso actual (role="status"); la lista visual es decorativa. Con «reducir movimiento», sin el pulso.
 */
export function Pensando({ cadaMs = CADA_MS }: { cadaMs?: number }) {
  const [paso, setPaso] = useState(0);
  useEffect(() => {
    if (paso >= PASOS_PENSANDO.length - 1) return;
    const reloj = window.setTimeout(() => setPaso((p) => p + 1), cadaMs);
    return () => window.clearTimeout(reloj);
  }, [paso, cadaMs]);

  return (
    <div className="pensando">
      <p className="pensando-lector" role="status">
        {PASOS_PENSANDO[paso]}
      </p>
      <ol className="pensando-pasos" aria-hidden="true">
        {PASOS_PENSANDO.map((texto, i) => (
          <li key={texto} className={i < paso ? "pensando-paso--hecho" : i === paso ? "pensando-paso--ahora" : undefined}>
            <span className="pensando-marca">{i < paso ? "✓" : ""}</span>
            {texto}
          </li>
        ))}
      </ol>
    </div>
  );
}

import { useEffect, useState } from "react";
import { porcentaje } from "../sesion/hoy/textos";

const RADIO = 70;
const CIRCUNFERENCIA = 2 * Math.PI * RADIO;

type Props = { valor: number; color: "azul" | "naranja" | "morado"; etiqueta: string };

/** Anillo de avance (0 a 1) que se llena al aparecer. El número va en el centro: el color nunca va solo. */
export function Anillo({ valor, color, etiqueta }: Props) {
  const [mostrado, setMostrado] = useState(0);
  useEffect(() => {
    // Un cuadro después de montar, para que la transición de CSS se vea.
    const id = requestAnimationFrame(() => setMostrado(Math.min(Math.max(valor, 0), 1)));
    return () => cancelAnimationFrame(id);
  }, [valor]);
  const texto = porcentaje(valor);
  return (
    <div
      className={`anillo anillo-${color}`}
      role="img"
      aria-label={`${etiqueta}: ${texto} de avance`}
    >
      <svg viewBox="0 0 168 168" aria-hidden="true">
        <circle className="anillo-fondo" cx="84" cy="84" r={RADIO} />
        <circle
          className="anillo-valor"
          cx="84"
          cy="84"
          r={RADIO}
          strokeDasharray={CIRCUNFERENCIA}
          strokeDashoffset={CIRCUNFERENCIA * (1 - mostrado)}
        />
      </svg>
      <div className="anillo-centro" aria-hidden="true">
        <span className="anillo-cifra">{texto}</span>
        <span className="secundario etiqueta">de avance</span>
      </div>
    </div>
  );
}

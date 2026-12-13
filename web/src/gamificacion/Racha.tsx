import type { CSSProperties } from "react";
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

/** La llama de la racha (SPEC §7). Siempre va con el número de días en texto: el color nunca va solo. */
export function Racha({ dias, practicoHoy, crece = false, tamano = "chica", detalle }: Props) {
  const apagada = dias === 0;
  const lado = tamano === "grande" ? 44 : 22;
  const etiqueta = apagada
    ? "Sin racha"
    : `Racha de ${dias} ${dias === 1 ? "día" : "días"}${practicoHoy ? "" : ", practica hoy para no perderla"}`;
  return (
    <span
      className={clases(
        "racha",
        tamano === "grande" && "racha-grande",
        apagada && "racha-apagada",
        crece && "racha-crece",
        !apagada && practicoHoy && tamano === "grande" && "racha-viva",
      )}
      style={{ "--escala": escalaRacha(dias) } as CSSProperties}
      aria-label={etiqueta}
      role="img"
    >
      <svg className="racha-llama" width={lado} height={lado * 1.3} viewBox="0 0 24 31" aria-hidden="true">
        <path
          d="M12 1c1.2 5.2 7.5 8.6 7.5 16.4A7.5 7.5 0 0 1 12 30a7.5 7.5 0 0 1-7.5-7.6c0-4.1 2.3-6.6 3.6-8.7.3 2.5 1.4 4.1 3 4.6C9.9 14 10.3 7 12 1z"
          fill="#ff9600"
          stroke="#e07a00"
          strokeWidth="1.2"
          strokeLinejoin="round"
        />
        <path
          d="M12.2 15.5c.8 2.6 3.8 4.3 3.8 8.3a4 4 0 0 1-8 0c0-2.5 1.5-3.9 2.4-5.1.3 1.3 1 2.1 1.8 2.4-.6-2-.6-3.7 0-5.6z"
          fill="#ffc800"
        />
      </svg>
      {tamano === "grande" ? (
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

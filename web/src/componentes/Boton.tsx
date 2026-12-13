import type { ButtonHTMLAttributes, ReactNode } from "react";
import { clases } from "./clases";
import "./componentes.css";

type Props = ButtonHTMLAttributes<HTMLButtonElement> & {
  /** principal: fondo --primario y letra --sobre-primario · secundario: fondo de tarjeta, borde gris y texto azul. */
  variante?: "principal" | "secundario";
  icono?: ReactNode;
};

export function Boton({ variante = "principal", icono, className, children, type = "button", ...resto }: Props) {
  return (
    <button type={type} className={clases("boton", `boton-${variante}`, className)} {...resto}>
      {icono && (
        <span className="boton-icono" aria-hidden="true">
          {icono}
        </span>
      )}
      <span>{children}</span>
    </button>
  );
}

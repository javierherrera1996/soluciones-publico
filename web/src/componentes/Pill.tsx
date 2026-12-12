import type { ReactNode } from "react";
import type { Rol } from "../lib/tipos";
import { clases } from "./clases";
import "./componentes.css";

export type ColorPill = "naranja" | "azul" | "morado" | "verde" | "gris";

type Props = { color?: ColorPill; className?: string; children: ReactNode };

/** Etiqueta redonda con borde de 2 px (SPEC §15). El color siempre va con texto. */
export function Pill({ color = "gris", className, children }: Props) {
  return <span className={clases("pill", `pill-${color}`, className)}>{children}</span>;
}

/** Rol en una pill: Usuario azul, Admin morado. */
export function PillRol({ rol, className }: { rol: Rol; className?: string }) {
  return rol === "admin" ? (
    <Pill color="morado" className={className}>
      Admin
    </Pill>
  ) : (
    <Pill color="azul" className={className}>
      Usuario
    </Pill>
  );
}

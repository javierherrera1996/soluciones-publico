import type { HTMLAttributes } from "react";
import { clases } from "./clases";
import "./componentes.css";

export type TonoTarjeta = "neutro" | "verde" | "azul" | "naranja" | "rojo" | "morado";

type Props = HTMLAttributes<HTMLElement> & {
  tono?: TonoTarjeta;
  como?: "section" | "article" | "div" | "li";
};

/** Tarjeta con relieve (SPEC §15): radio 20, borde de 3 px y de 7 px abajo. */
export function Tarjeta({ tono = "neutro", como: Etiqueta = "section", className, ...resto }: Props) {
  return <Etiqueta className={clases("tarjeta", tono !== "neutro" && `tarjeta-${tono}`, className)} {...resto} />;
}

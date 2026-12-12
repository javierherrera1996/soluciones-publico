import type { ReactNode } from "react";
import { Tarjeta } from "../componentes/Tarjeta";
import "./paginas.css";

type Props = { titulo: string; descripcion: string; children?: ReactNode };

/** Marcador de posición para las pantallas que llegan en HAC-13 y HAC-14. */
export function EnConstruccion({ titulo, descripcion, children }: Props) {
  return (
    <div className="pagina">
      <header className="pagina-encabezado">
        <h1>{titulo}</h1>
      </header>
      <Tarjeta tono="azul">
        <h2>Muy pronto</h2>
        <p>{descripcion}</p>
      </Tarjeta>
      {children}
    </div>
  );
}

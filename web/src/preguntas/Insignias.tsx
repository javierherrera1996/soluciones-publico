import { Pill } from "../componentes/Pill";
import { ESTADOS, ORIGENES } from "./formato";
import type { PreguntaAdmin } from "./tipos";

/** Estado (Borrador naranja, Aprobada verde, Descartada gris) y, si falta, «Sin cita» en rojo. */
export function InsigniasEstado({ pregunta }: { pregunta: Pick<PreguntaAdmin, "estado" | "cita_verificada"> }) {
  const { nombre, color } = ESTADOS[pregunta.estado];
  return (
    <span className="preguntas-insignias">
      <Pill color={color}>{nombre}</Pill>
      {!pregunta.cita_verificada && <span className="pill preguntas-pill-sin-cita">Sin cita</span>}
    </span>
  );
}

/** Origen: Semilla azul, Manual gris, IA morado. */
export function InsigniaOrigen({ origen }: Pick<PreguntaAdmin, "origen">) {
  const { nombre, color } = ORIGENES[origen];
  return <Pill color={color}>{nombre}</Pill>;
}

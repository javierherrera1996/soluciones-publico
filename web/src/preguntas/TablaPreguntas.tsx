import type { ReactNode } from "react";
import { nombreHabilidad, TIPOS } from "./formato";
import { InsigniaOrigen, InsigniasEstado } from "./Insignias";
import type { PreguntaAdmin } from "./tipos";

type Props = {
  preguntas: PreguntaAdmin[];
  /** id de la pregunta con el detalle abierto, o null. */
  abierta: string | null;
  alAlternar: (id: string) => void;
  /** El detalle de la pregunta abierta. */
  detalle: (pregunta: PreguntaAdmin) => ReactNode;
};

export const idDetalle = (id: string) => `preguntas-detalle-${id}`;

/**
 * Una sola tabla para los dos tamaños: en computador se ve como tabla y en celular cada pregunta es una
 * tarjeta (preguntas.css). Cada pregunta es un <tbody> con su fila y, si está abierta, la fila del detalle.
 * Los roles ARIA explícitos mantienen la tabla aunque cambie su display.
 */
export function TablaPreguntas({ preguntas, abierta, alAlternar, detalle }: Props) {
  return (
    <div className="preguntas-tabla-marco">
      <table className="preguntas-tabla" role="table">
        <caption className="solo-lector">Preguntas del banco con su estado, origen y habilidad</caption>
        <thead role="rowgroup">
          <tr role="row">
            <th scope="col" role="columnheader">
              Pregunta
            </th>
            <th scope="col" role="columnheader">
              Estado
            </th>
            <th scope="col" role="columnheader">
              Origen
            </th>
            <th scope="col" role="columnheader">
              Habilidad
            </th>
            <th scope="col" role="columnheader">
              <span className="solo-lector">Detalle</span>
            </th>
          </tr>
        </thead>
        {preguntas.map((pregunta) => {
          const abiertaAqui = pregunta.id === abierta;
          return (
            <tbody key={pregunta.id} role="rowgroup" className={abiertaAqui ? "preguntas-item preguntas-item-abierto" : "preguntas-item"}>
              <tr role="row" className="preguntas-fila">
                <td role="cell" className="preguntas-celda-enunciado">
                  <strong className="preguntas-enunciado">{pregunta.enunciado}</strong>
                  <span className="preguntas-tipo">{TIPOS[pregunta.tipo]}</span>
                </td>
                <td role="cell" className="preguntas-celda-estado">
                  <InsigniasEstado pregunta={pregunta} />
                </td>
                <td role="cell" className="preguntas-celda-origen">
                  <InsigniaOrigen origen={pregunta.origen} />
                </td>
                <td role="cell" className="preguntas-celda-habilidad">
                  {pregunta.habilidad ? nombreHabilidad(pregunta.habilidad) : <span className="preguntas-apagado">Sin habilidad</span>}
                  {pregunta.curso && <span className="preguntas-curso">{pregunta.curso}</span>}
                </td>
                <td role="cell" className="preguntas-celda-accion">
                  <button
                    type="button"
                    className="enlace preguntas-alternar"
                    aria-expanded={abiertaAqui}
                    aria-controls={abiertaAqui ? idDetalle(pregunta.id) : undefined}
                    onClick={() => alAlternar(pregunta.id)}
                  >
                    {abiertaAqui ? "Ocultar detalle" : "Ver detalle"}
                    <span className="solo-lector">: {pregunta.enunciado}</span>
                  </button>
                </td>
              </tr>
              {abiertaAqui && (
                <tr role="row" className="preguntas-fila-detalle">
                  <td role="cell" colSpan={5} id={idDetalle(pregunta.id)}>
                    {detalle(pregunta)}
                  </td>
                </tr>
              )}
            </tbody>
          );
        })}
      </table>
    </div>
  );
}

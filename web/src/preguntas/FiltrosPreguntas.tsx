import { useRef, type KeyboardEvent } from "react";
import { clases } from "../componentes/clases";
import { MAX_BUSQUEDA } from "./consultas";
import { ORIGENES } from "./formato";
import type { ConteoPreguntas, EstadoPregunta, OrigenPregunta } from "./tipos";

type Pestana = { estado: EstadoPregunta | null; etiqueta: string; clave: keyof ConteoPreguntas };

const PESTANAS: readonly Pestana[] = [
  { estado: null, etiqueta: "Todas", clave: "todas" },
  { estado: "borrador", etiqueta: "Borradores", clave: "borrador" },
  { estado: "aprobada", etiqueta: "Aprobadas", clave: "aprobada" },
  { estado: "descartada", etiqueta: "Descartadas", clave: "descartada" },
];

/** id de la pestaña de un estado, para que la lista diga qué pestaña la controla. */
export const idPestana = (estado: EstadoPregunta | null) => `preguntas-pestana-${estado ?? "todas"}`;

type Props = {
  estado: EstadoPregunta | null;
  alCambiarEstado: (estado: EstadoPregunta | null) => void;
  origen: OrigenPregunta | null;
  alCambiarOrigen: (origen: OrigenPregunta | null) => void;
  conteo: ConteoPreguntas | undefined;
  busqueda: string;
  alBuscar: (texto: string) => void;
  /** id del panel con la lista (aria-controls de las pestañas). */
  idLista: string;
};

/** Pestañas por estado con el conteo de la API, origen y buscador. */
export function FiltrosPreguntas({ estado, alCambiarEstado, origen, alCambiarOrigen, conteo, busqueda, alBuscar, idLista }: Props) {
  const botones = useRef<Array<HTMLButtonElement | null>>([]);
  const activa = Math.max(
    0,
    PESTANAS.findIndex((p) => p.estado === estado),
  );

  // Flechas, Inicio y Fin mueven entre pestañas (patrón de pestañas de WAI-ARIA, con activación automática).
  function alTeclear(evento: KeyboardEvent<HTMLDivElement>) {
    const ultima = PESTANAS.length - 1;
    const destinos: Record<string, number> = {
      ArrowRight: activa === ultima ? 0 : activa + 1,
      ArrowLeft: activa === 0 ? ultima : activa - 1,
      Home: 0,
      End: ultima,
    };
    const destino = destinos[evento.key];
    if (destino === undefined) return;
    evento.preventDefault();
    alCambiarEstado(PESTANAS[destino].estado);
    botones.current[destino]?.focus();
  }

  return (
    <div className="preguntas-filtros">
      <div className="preguntas-pestanas" role="tablist" aria-label="Filtrar por estado" onKeyDown={alTeclear}>
        {PESTANAS.map((pestana, i) => {
          const seleccionada = i === activa;
          const cuantas = conteo?.[pestana.clave];
          return (
            <button
              key={pestana.clave}
              ref={(boton) => {
                botones.current[i] = boton;
              }}
              id={idPestana(pestana.estado)}
              type="button"
              role="tab"
              aria-selected={seleccionada}
              aria-controls={idLista}
              tabIndex={seleccionada ? 0 : -1}
              className={clases("preguntas-pestana", seleccionada && "preguntas-pestana-activa")}
              onClick={() => alCambiarEstado(pestana.estado)}
            >
              {cuantas === undefined ? pestana.etiqueta : `${pestana.etiqueta} · ${cuantas}`}
            </button>
          );
        })}
      </div>

      <div className="preguntas-campos">
        <div className="preguntas-campo-origen">
          <label htmlFor="preguntas-origen" className="preguntas-etiqueta">
            Origen
          </label>
          <select
            id="preguntas-origen"
            className="campo-texto"
            value={origen ?? ""}
            onChange={(e) => alCambiarOrigen((e.target.value || null) as OrigenPregunta | null)}
          >
            <option value="">Todos los orígenes</option>
            {(Object.keys(ORIGENES) as OrigenPregunta[]).map((o) => (
              <option key={o} value={o}>
                {ORIGENES[o].largo}
              </option>
            ))}
          </select>
        </div>
        <form className="preguntas-buscador" role="search" onSubmit={(e) => e.preventDefault()}>
          <label htmlFor="preguntas-buscar" className="preguntas-etiqueta">
            Buscar
          </label>
          <input
            id="preguntas-buscar"
            className="campo-texto"
            type="search"
            placeholder="Texto, curso o habilidad"
            autoComplete="off"
            maxLength={MAX_BUSQUEDA}
            value={busqueda}
            onChange={(e) => alBuscar(e.target.value)}
          />
        </form>
      </div>
    </div>
  );
}

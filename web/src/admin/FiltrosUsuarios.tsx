import { useRef, type KeyboardEvent } from "react";
import { clases } from "../componentes/clases";
import type { Rol } from "../lib/tipos";
import type { ConteoRoles } from "./tipos";
import { MAX_BUSQUEDA } from "./usuarios";

type Pestana = { rol: Rol | null; etiqueta: string; clave: keyof ConteoRoles };

const PESTANAS: readonly Pestana[] = [
  { rol: null, etiqueta: "Todos", clave: "todos" },
  { rol: "admin", etiqueta: "Admin", clave: "admin" },
  { rol: "usuario", etiqueta: "Usuarios", clave: "usuario" },
];

/** id de la pestaña de un rol, para que la lista diga qué pestaña la controla. */
export const idPestana = (rol: Rol | null) => `usuarios-pestana-${rol ?? "todos"}`;

type Props = {
  rol: Rol | null;
  alCambiarRol: (rol: Rol | null) => void;
  conteo: ConteoRoles | undefined;
  busqueda: string;
  alBuscar: (texto: string) => void;
  /** id del panel con la lista (aria-controls de las pestañas). */
  idLista: string;
};

/** Buscador por nombre o correo y pestañas Todos / Admin / Usuarios con el conteo de la API. */
export function FiltrosUsuarios({ rol, alCambiarRol, conteo, busqueda, alBuscar, idLista }: Props) {
  const botones = useRef<Array<HTMLButtonElement | null>>([]);
  const activa = Math.max(
    0,
    PESTANAS.findIndex((p) => p.rol === rol),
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
    alCambiarRol(PESTANAS[destino].rol);
    botones.current[destino]?.focus();
  }

  return (
    <div className="usuarios-filtros">
      <form className="usuarios-buscador" role="search" onSubmit={(e) => e.preventDefault()}>
        <label htmlFor="usuarios-buscar" className="solo-lector">
          Buscar por nombre o correo
        </label>
        <input
          id="usuarios-buscar"
          className="campo-texto"
          type="search"
          placeholder="Buscar por nombre o correo"
          autoComplete="off"
          maxLength={MAX_BUSQUEDA}
          value={busqueda}
          onChange={(e) => alBuscar(e.target.value)}
        />
      </form>

      <div className="usuarios-pestanas" role="tablist" aria-label="Filtrar por rol" onKeyDown={alTeclear}>
        {PESTANAS.map((pestana, i) => {
          const seleccionada = i === activa;
          const cuantos = conteo?.[pestana.clave];
          return (
            <button
              key={pestana.clave}
              ref={(boton) => {
                botones.current[i] = boton;
              }}
              id={idPestana(pestana.rol)}
              type="button"
              role="tab"
              aria-selected={seleccionada}
              aria-controls={idLista}
              tabIndex={seleccionada ? 0 : -1}
              className={clases("usuarios-pestana", seleccionada && "usuarios-pestana-activa")}
              onClick={() => alCambiarRol(pestana.rol)}
            >
              {cuantos === undefined ? pestana.etiqueta : `${pestana.etiqueta} · ${cuantos}`}
            </button>
          );
        })}
      </div>
    </div>
  );
}

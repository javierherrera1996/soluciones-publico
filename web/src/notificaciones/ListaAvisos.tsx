import { useEffect, useRef, type Ref } from "react";
import { useNavigate } from "react-router";
import { clases } from "../componentes/clases";
import { Pill } from "../componentes/Pill";
import { ErrorApi, MENSAJE_INESPERADO } from "../lib/api";
import { useAvisos, useMarcarLeida, useMarcarTodas } from "./consultas";
import { esRutaInterna, haceCuanto } from "./formato";
import type { Notificacion, TipoNotificacion } from "./tipos";
import "./notificaciones.css";

/** Color de la marca de cada tipo (SPEC §15): racha en naranja, práctica en azul, admin en morado. */
const TONO: Record<TipoNotificacion, string> = {
  recordatorio: "azul",
  racha_en_riesgo: "naranja",
  repaso: "azul",
  preguntas_nuevas: "morado",
  rol_cambiado: "morado",
  sistema: "verde",
};

type Props = {
  id: string;
  ref?: Ref<HTMLElement>;
  alCerrar: () => void;
  /** Se tocó un aviso con ruta: la campana se cierra y la app va a esa ruta. */
  alAbrirAviso: () => void;
};

/** Panel con los avisos, los más recientes primero. Cada uno se puede abrir o marcar como leído. */
export function ListaAvisos({ id, ref, alCerrar, alAbrirAviso }: Props) {
  const avisos = useAvisos();
  const marcar = useMarcarLeida();
  const marcarTodas = useMarcarTodas();
  const navegar = useNavigate();
  const titulo = useRef<HTMLHeadingElement>(null);

  // Al abrir, el foco va al título del panel (y no se queda en la campana).
  useEffect(() => titulo.current?.focus(), []);

  const lista = avisos.data?.notificaciones ?? [];
  const sinLeer = lista.filter((n) => !n.leida);
  const fallo = marcar.error ?? marcarTodas.error;

  const abrir = (aviso: Notificacion) => {
    if (!aviso.leida) marcar.mutate(aviso.id);
    if (esRutaInterna(aviso.url)) {
      alAbrirAviso();
      void navegar(aviso.url);
    }
  };

  return (
    <section ref={ref} id={id} className="avisos-panel" role="dialog" aria-modal="false" aria-labelledby={`${id}-titulo`}>
      <header className="avisos-encabezado">
        <h2 id={`${id}-titulo`} ref={titulo} tabIndex={-1}>
          Avisos
        </h2>
        <button type="button" className="avisos-cerrar" aria-label="Cerrar avisos" onClick={alCerrar}>
          ×
        </button>
      </header>

      {sinLeer.length > 0 && (
        <button
          type="button"
          className="enlace avisos-todas"
          onClick={() => marcarTodas.mutate(sinLeer.map((n) => n.id))}
          disabled={marcarTodas.isPending}
        >
          Marcar todos como leídos
        </button>
      )}

      {fallo && (
        <p className="avisos-error" role="alert">
          {fallo instanceof ErrorApi ? fallo.message : MENSAJE_INESPERADO}
        </p>
      )}

      {avisos.isPending ? (
        <p className="secundario" role="status">
          Cargando tus avisos…
        </p>
      ) : avisos.isError && lista.length === 0 ? (
        <div className="avisos-vacio" role="alert">
          <p>No pudimos cargar tus avisos.</p>
          <button type="button" className="enlace" onClick={() => void avisos.refetch()}>
            Reintentar
          </button>
        </div>
      ) : lista.length === 0 ? (
        <p className="avisos-vacio secundario">No tienes avisos por ahora. ¡Sigue practicando!</p>
      ) : (
        <ul className="avisos-lista" aria-label="Tus avisos">
          {lista.map((aviso) => (
            <li key={aviso.id} className={clases("avisos-item", !aviso.leida && "avisos-item-nuevo")}>
              <button type="button" className="avisos-item-abrir" onClick={() => abrir(aviso)}>
                <span className={`avisos-item-marca avisos-item-marca-${TONO[aviso.tipo] ?? "verde"}`} aria-hidden="true" />
                <span className="avisos-item-texto">
                  <strong>{aviso.titulo}</strong>
                  <span>{aviso.cuerpo}</span>
                  <span className="avisos-item-pie">
                    {!aviso.leida && <Pill color="naranja">Nuevo</Pill>}
                    <time dateTime={aviso.creada} className="etiqueta secundario">
                      {haceCuanto(aviso.creada)}
                    </time>
                  </span>
                </span>
              </button>
              {!aviso.leida && (
                <button
                  type="button"
                  className="enlace avisos-item-marcar"
                  aria-label={`Marcar como leído: ${aviso.titulo}`}
                  onClick={() => marcar.mutate(aviso.id)}
                >
                  Marcar como leído
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

import { useSyncExternalStore } from "react";
import { avisosActuales, cerrarAviso, suscribirAvisos, type TonoAviso } from "./avisos";
import "./avisos.css";

const ICONO: Record<TonoAviso, string> = { exito: "✓", info: "i", logro: "★" };

/**
 * Zona de avisos breves, abajo de la pantalla (encima de la barra de navegación en el celular). `aria-live="polite"`:
 * el lector los lee sin interrumpir. Cada aviso se cierra solo en unos 4 s o con su botón. No suena: los sonidos
 * ya los pone quien celebra.
 */
export function ZonaAvisos() {
  const avisos = useSyncExternalStore(suscribirAvisos, avisosActuales, avisosActuales);
  return (
    <section className="avisos-zona" aria-label="Avisos" aria-live="polite" aria-relevant="additions text">
      {avisos.map((a) => (
        <div key={a.id} className={`aviso aviso--${a.tono}`} role="status">
          <span className="aviso-icono" aria-hidden="true">
            {ICONO[a.tono]}
          </span>
          <div className="aviso-texto">
            <strong>{a.texto}</strong>
            {a.detalle && <span>{a.detalle}</span>}
          </div>
          <button type="button" className="aviso-cerrar" aria-label={`Cerrar aviso: ${a.texto}`} onClick={() => cerrarAviso(a.id)}>
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" aria-hidden="true">
              <path d="M6 6l12 12M18 6 6 18" />
            </svg>
          </button>
        </div>
      ))}
    </section>
  );
}

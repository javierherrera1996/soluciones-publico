import type { ReactNode } from "react";
import { Boton } from "./Boton";
import { Tarjeta } from "./Tarjeta";
import "./estado-seccion.css";

// Carga, vacío y error dentro de una página (PantallaEstado.tsx cubre la pantalla completa de la sesión).

export function EstadoCargando({ texto = "Cargando…" }: { texto?: string }) {
  return (
    <div className="estado-seccion" role="status" aria-live="polite">
      <span className="estado-seccion-puntos" aria-hidden="true">
        <span />
        <span />
        <span />
      </span>
      <p className="secundario">{texto}</p>
    </div>
  );
}

type PropsVacio = { titulo: string; children?: ReactNode };

export function EstadoVacio({ titulo, children }: PropsVacio) {
  return (
    <Tarjeta className="estado-seccion-tarjeta" role="status">
      <h2>{titulo}</h2>
      {children}
    </Tarjeta>
  );
}

type PropsError = { titulo: string; mensaje: string; alReintentar?: () => void; reintentando?: boolean };

export function EstadoError({ titulo, mensaje, alReintentar, reintentando = false }: PropsError) {
  return (
    <Tarjeta tono="rojo" className="estado-seccion-tarjeta" role="alert">
      <h2>{titulo}</h2>
      <p>{mensaje}</p>
      {alReintentar && (
        <div className="estado-seccion-acciones">
          <Boton variante="secundario" onClick={alReintentar} disabled={reintentando}>
            {reintentando ? "Reintentando…" : "Reintentar"}
          </Boton>
        </div>
      )}
    </Tarjeta>
  );
}

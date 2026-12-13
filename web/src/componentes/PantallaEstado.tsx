import { useSesion } from "../sesion/sesion";
import { Boton } from "./Boton";
import { Marca } from "./Marca";
import { Tarjeta } from "./Tarjeta";
import "./componentes.css";

export function PantallaCarga() {
  return (
    <div className="pantalla-estado" role="status" aria-live="polite">
      <p>
        <Marca grande />
      </p>
      <p className="secundario">Cargando…</p>
    </div>
  );
}

/** Cuando GET /v1/yo falla por algo distinto a un token vencido (p. ej. la API está caída). */
export function PantallaError() {
  const { error, reintentar, cerrarSesion } = useSesion();
  return (
    <div className="pantalla-estado">
      <Tarjeta tono="rojo" className="pantalla-estado-tarjeta" role="alert">
        <h2>No pudimos cargar tu cuenta</h2>
        <p>{error?.message ?? "Intenta de nuevo en un momento."}</p>
      </Tarjeta>
      <div className="pantalla-estado-acciones">
        <Boton onClick={reintentar}>Reintentar</Boton>
        <Boton variante="secundario" onClick={() => void cerrarSesion()}>
          Cerrar sesión
        </Boton>
      </div>
    </div>
  );
}

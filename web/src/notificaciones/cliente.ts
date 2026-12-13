import { createContext, useContext } from "react";
import { config } from "../config";
import { crearClienteApi, ErrorApi, type OpcionesCliente } from "../lib/api";
import { fuente } from "../sesion/instancias";

/**
 * PUT y DELETE para las notificaciones.
 *
 * El cliente de lib/api.ts trae get, post y patch, y este PR no lo cambia. PUT /v1/notificaciones/preferencias y
 * DELETE /v1/notificaciones/suscripcion usan el mismo `crearClienteApi` (mismo token, cabeceras y manejo de
 * errores) con un fetch que solo cambia el método. GET y POST siguen saliendo por `useSesion().api`.
 */
export type ClienteAvisos = {
  put<T>(ruta: string, cuerpo: unknown): Promise<T>;
  delete<T>(ruta: string, cuerpo?: unknown): Promise<T>;
};

export function crearClienteAvisos(opciones: OpcionesCliente): ClienteAvisos {
  const pedirRed = opciones.fetch ?? ((entrada: RequestInfo | URL, init?: RequestInit) => fetch(entrada, init));
  const conMetodo = (metodo: "PUT" | "DELETE") =>
    crearClienteApi({ ...opciones, fetch: (entrada, init) => pedirRed(entrada, { ...init, method: metodo }) });
  const put = conMetodo("PUT");
  const borrar = conMetodo("DELETE");
  return {
    put: (ruta, cuerpo) => put.post(ruta, cuerpo),
    delete: (ruta, cuerpo) => borrar.post(ruta, cuerpo),
  };
}

/** En la app: la misma API y el mismo token que `api` de sesion/instancias.ts. Las pruebas ponen el suyo. */
const ContextoClienteAvisos = createContext<ClienteAvisos>(
  crearClienteAvisos({ baseUrl: config.apiUrl, obtenerToken: async () => (await fuente.leer())?.token ?? null }),
);

export const ProveedorClienteAvisos = ContextoClienteAvisos.Provider;

export function useClienteAvisos(): ClienteAvisos {
  return useContext(ContextoClienteAvisos);
}

/**
 * true si la API respondió NO_DISPONIBLE: p. ej. GET /v1/notificaciones/clave sin llaves VAPID. Cualquier 503
 * cuenta igual (un 503 de Vercel no trae el cuerpo del contrato).
 */
export function esNoDisponible(error: unknown): boolean {
  return error instanceof ErrorApi && (error.codigo === "NO_DISPONIBLE" || error.estado === 503);
}

// Solo para pruebas: abre la app con la sesión de Laura (usuario), el cliente real de la API y los manejadores de MSW.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { crearClienteApi } from "../lib/api";
import { Rutas } from "../Rutas";
import { TOKEN_SIMULADO, type FuenteSesion } from "../sesion/fuentes";
import { ProveedorSesion } from "../sesion/sesion";

export const URL_API = "https://api.ejemplo.test";

export function abrirApp(ruta = "/inicio") {
  const clienteQuery = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false }, mutations: { retry: false } },
  });
  const fuente: FuenteSesion = {
    leer: async () => ({ usuarioId: TOKEN_SIMULADO.usuario, token: TOKEN_SIMULADO.usuario }),
    escuchar: () => () => {},
    cerrar: async () => {},
  };
  const api = crearClienteApi({ baseUrl: URL_API, obtenerToken: async () => TOKEN_SIMULADO.usuario });
  render(
    <QueryClientProvider client={clienteQuery}>
      <ProveedorSesion fuente={fuente} api={api}>
        <MemoryRouter initialEntries={[ruta]}>
          <Rutas />
        </MemoryRouter>
      </ProveedorSesion>
    </QueryClientProvider>,
  );
  return { clienteQuery };
}

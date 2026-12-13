// Solo para pruebas: monta un componente de avisos con React Query, la sesión simulada del rol pedido, el cliente
// real de la API apuntando a https://api.ejemplo.test (MSW responde) y un router que deja ver la ruta actual.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { vi } from "vitest";
import yoAdmin from "../../../contratos/ejemplos/yo.admin.json";
import yoUsuario from "../../../contratos/ejemplos/yo.json";
import { crearClienteApi } from "../lib/api";
import type { Rol, Yo } from "../lib/tipos";
import { TOKEN_SIMULADO } from "../sesion/fuentes";
import { ContextoSesion, type ValorSesion } from "../sesion/sesion";
import { crearClienteAvisos, ProveedorClienteAvisos } from "./cliente";

export const BASE = "https://api.ejemplo.test";

function Ubicacion() {
  return <output data-testid="ubicacion">{useLocation().pathname}</output>;
}

export function montar(ui: ReactNode, { rol = "usuario" as Rol, ruta = "/perfil" } = {}) {
  const clienteQuery = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false }, mutations: { retry: false } },
  });
  const yo = (rol === "admin" ? yoAdmin : yoUsuario) as Yo;
  const obtenerToken = async () => TOKEN_SIMULADO[rol];
  const sesion: ValorSesion = {
    estado: "dentro",
    perfil: yo.perfil,
    juego: yo.juego,
    error: null,
    api: crearClienteApi({ baseUrl: BASE, obtenerToken }),
    cerrarSesion: vi.fn(async () => {}),
    reintentar: vi.fn(),
  };
  const resultado = render(
    <QueryClientProvider client={clienteQuery}>
      <ContextoSesion.Provider value={sesion}>
        <ProveedorClienteAvisos value={crearClienteAvisos({ baseUrl: BASE, obtenerToken })}>
          <MemoryRouter initialEntries={[ruta]}>
            <Routes>
              <Route path="*" element={ui} />
            </Routes>
            <Ubicacion />
          </MemoryRouter>
        </ProveedorClienteAvisos>
      </ContextoSesion.Provider>
    </QueryClientProvider>,
  );
  return { ...resultado, clienteQuery };
}

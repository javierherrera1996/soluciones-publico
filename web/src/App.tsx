import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter } from "react-router";
import { Rutas } from "./Rutas";
import { api, fuente } from "./sesion/instancias";
import { ProveedorSesion } from "./sesion/sesion";

const clienteQuery = new QueryClient({
  defaultOptions: { queries: { refetchOnWindowFocus: false } },
});

export default function App() {
  return (
    <QueryClientProvider client={clienteQuery}>
      <ProveedorSesion fuente={fuente} api={api}>
        <BrowserRouter>
          <Rutas />
        </BrowserRouter>
      </ProveedorSesion>
    </QueryClientProvider>
  );
}

import { QueryClient, QueryClientContext, QueryClientProvider } from "@tanstack/react-query";
import { useContext, type ReactNode } from "react";

let respaldo: QueryClient | undefined;

/**
 * La app siempre monta QueryClientProvider (App.tsx). Algunas pruebas de rutas (sesion/guardas.test.tsx)
 * montan las páginas sin él; para que no fallen, aquí se usa un cliente propio solo en ese caso.
 */
export function ClienteQueryDeRespaldo({ children }: { children: ReactNode }) {
  const cliente = useContext(QueryClientContext);
  if (cliente) return children;
  respaldo ??= new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return <QueryClientProvider client={respaldo}>{children}</QueryClientProvider>;
}

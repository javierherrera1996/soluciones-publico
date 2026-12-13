// @vitest-environment jsdom
// «Documentos» en el menú del admin (componentes/Marco.tsx) y la ruta /documentos (Rutas.tsx).
import { cleanup, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import yoAdmin from "../../../contratos/ejemplos/yo.admin.json";
import yoUsuario from "../../../contratos/ejemplos/yo.json";
import type { ClienteApi } from "../lib/api";
import type { Yo } from "../lib/tipos";
import { Rutas } from "../Rutas";
import { ContextoSesion, type ValorSesion } from "../sesion/sesion";

afterEach(cleanup);

const api: ClienteApi = {
  get: vi.fn(async () => ({ documentos: [] })) as ClienteApi["get"],
  post: vi.fn(),
  patch: vi.fn(),
  put: vi.fn(),
};

function Ubicacion() {
  return <div data-testid="ubicacion">{useLocation().pathname}</div>;
}

function abrir(ruta: string, yo: Yo) {
  const sesion: ValorSesion = {
    estado: "dentro",
    perfil: yo.perfil,
    juego: yo.juego,
    error: null,
    api,
    cerrarSesion: vi.fn(async () => {}),
    reintentar: vi.fn(),
  };
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <ContextoSesion.Provider value={sesion}>
        <MemoryRouter initialEntries={[ruta]}>
          <Rutas />
          <Ubicacion />
        </MemoryRouter>
      </ContextoSesion.Provider>
    </QueryClientProvider>,
  );
  return screen.getByTestId("ubicacion").textContent;
}

describe("Documentos en la navegación", () => {
  it("un admin la ve en el menú y abre /documentos", () => {
    expect(abrir("/documentos", yoAdmin as Yo)).toBe("/documentos");
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Documentos");
    for (const menu of screen.getAllByRole("navigation", { name: "Principal" })) {
      const enlaces = within(menu).getAllByRole("link").map((a) => a.textContent);
      expect(enlaces).toEqual(["Panel", "Usuarios", "Casos", "Preguntas", "Documentos", "Aprendizaje", "Confianza e impacto"]);
      expect(within(menu).getByRole("link", { name: "Documentos" }).getAttribute("href")).toBe("/documentos");
    }
  });

  it("la barra de abajo tiene una columna por enlace", () => {
    abrir("/panel", yoAdmin as Yo);
    const abajo = document.querySelector<HTMLElement>(".nav-inferior");
    expect(abajo?.style.gridTemplateColumns).toBe("repeat(7, minmax(0, 1fr))");
  });

  it("un usuario no la ve y si abre /documentos vuelve a la sesión de hoy", () => {
    expect(abrir("/documentos", yoUsuario as Yo)).toBe("/sesion");
    for (const menu of screen.getAllByRole("navigation", { name: "Principal" })) {
      expect(within(menu).queryByRole("link", { name: "Documentos" })).toBeNull();
    }
  });
});

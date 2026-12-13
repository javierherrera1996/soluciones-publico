// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import yoAdmin from "../../../contratos/ejemplos/yo.admin.json";
import yoUsuario from "../../../contratos/ejemplos/yo.json";
import type { ClienteApi } from "../lib/api";
import type { Yo } from "../lib/tipos";
import { Rutas } from "../Rutas";
import { ContextoSesion, type ValorSesion } from "./sesion";

afterEach(cleanup);

const apiFalsa: ClienteApi = { get: vi.fn(), post: vi.fn(), patch: vi.fn(), put: vi.fn() };

function sesion(yo: Yo | null, cambios: Partial<ValorSesion> = {}): ValorSesion {
  return {
    estado: yo ? "dentro" : "fuera",
    perfil: yo?.perfil ?? null,
    juego: yo?.juego ?? null,
    error: null,
    api: apiFalsa,
    cerrarSesion: vi.fn(async () => {}),
    reintentar: vi.fn(),
    ...cambios,
  };
}

function Ubicacion() {
  return <div data-testid="ubicacion">{useLocation().pathname}</div>;
}

function abrir(ruta: string, valor: ValorSesion) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <ContextoSesion.Provider value={valor}>
        <MemoryRouter initialEntries={[ruta]}>
          <Rutas />
          <Ubicacion />
        </MemoryRouter>
      </ContextoSesion.Provider>
    </QueryClientProvider>,
  );
  return screen.getByTestId("ubicacion").textContent;
}

const usuario = yoUsuario as Yo;
const admin = yoAdmin as Yo;

describe("guardas por rol", () => {
  it("un usuario que abre /panel vuelve a la sesión de hoy", () => {
    expect(abrir("/panel", sesion(usuario))).toBe("/sesion");
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Sesión de hoy");
  });

  it("un admin que abre /inicio vuelve a /panel", () => {
    expect(abrir("/inicio", sesion(admin))).toBe("/panel");
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Panel");
  });

  it("cada rol se queda en sus propias rutas", () => {
    expect(abrir("/liga", sesion(usuario))).toBe("/liga");
    cleanup();
    expect(abrir("/usuarios", sesion(admin))).toBe("/usuarios");
  });

  it("quien no ha entrado va a /ingresar", () => {
    expect(abrir("/inicio", sesion(null))).toBe("/ingresar");
    cleanup();
    expect(abrir("/panel", sesion(null))).toBe("/ingresar");
    expect(screen.getByRole("button", { name: /entrar con google/i })).toBeTruthy();
  });

  it("la raíz manda a cada quien a su ruta inicial", () => {
    expect(abrir("/", sesion(usuario))).toBe("/sesion");
    cleanup();
    expect(abrir("/", sesion(admin))).toBe("/panel");
    cleanup();
    expect(abrir("/", sesion(null))).toBe("/ingresar");
  });

  it("quien ya entró y abre /ingresar va a su ruta inicial", () => {
    expect(abrir("/ingresar", sesion(admin))).toBe("/panel");
  });

  it("muestra la carga mientras no se sabe quién entró", () => {
    expect(abrir("/panel", sesion(null, { estado: "cargando" }))).toBe("/panel");
    expect(screen.getByRole("status").textContent).toContain("Cargando");
  });

  it("muestra siempre los botones de la demo, con o sin modo mocks", () => {
    abrir("/ingresar", sesion(null));
    expect(screen.getByRole("button", { name: /probar como usuario/i })).toBeTruthy();
    cleanup();
    abrir("/ingresar", sesion(null, { entrarDemo: vi.fn(async () => {}) }));
    expect(screen.getByRole("button", { name: /probar como usuario/i })).toBeTruthy();
    expect(screen.getByRole("button", { name: /ver panel de administración/i })).toBeTruthy();
  });

  it("no muestra «Entrar con Microsoft» sin VITE_INGRESO_MICROSOFT", () => {
    abrir("/ingresar", sesion(null));
    expect(screen.queryByRole("button", { name: /entrar con microsoft/i })).toBeNull();
  });
});

// @vitest-environment jsdom
// Bienvenida de la primera vez: aparece una vez, «Saltar» y Esc funcionan, guarda en localStorage y el admin no la ve.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { setupServer } from "msw/node";
import { MemoryRouter } from "react-router";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import yoUsuario from "../../../contratos/ejemplos/yo.json";
import { manejadores } from "../../mocks/manejadores";
import { crearClienteApi } from "../lib/api";
import type { Rol } from "../lib/tipos";
import { URL_API } from "../practica/pruebas-utiles";
import { Rutas } from "../Rutas";
import { TOKEN_SIMULADO, type FuenteSesion } from "../sesion/fuentes";
import { ProveedorSesion } from "../sesion/sesion";
import { ajustesBienvenida, claveBienvenida, leerBienvenida } from "./almacen";

const servidor = setupServer(...manejadores);
const ID = yoUsuario.perfil.id;

beforeAll(() => servidor.listen());
beforeEach(() => {
  localStorage.clear();
  ajustesBienvenida.activa = true;
});
afterEach(() => {
  cleanup();
  servidor.resetHandlers();
  ajustesBienvenida.activa = false;
});
afterAll(() => servidor.close());

function abrir(ruta: string, rol: Rol = "usuario") {
  const clienteQuery = new QueryClient({ defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } } });
  const fuente: FuenteSesion = {
    leer: async () => ({ usuarioId: TOKEN_SIMULADO[rol], token: TOKEN_SIMULADO[rol] }),
    escuchar: () => () => {},
    cerrar: async () => {},
  };
  const api = crearClienteApi({ baseUrl: URL_API, obtenerToken: async () => TOKEN_SIMULADO[rol] });
  render(
    <QueryClientProvider client={clienteQuery}>
      <ProveedorSesion fuente={fuente} api={api}>
        <MemoryRouter initialEntries={[ruta]}>
          <Rutas />
        </MemoryRouter>
      </ProveedorSesion>
    </QueryClientProvider>,
  );
}

const dialogo = () => screen.findByRole("dialog", { name: /te damos la bienvenida/i });

describe("Bienvenida (onboarding)", () => {
  it("aparece la primera vez, recorre los 4 pasos, guarda entidad, canal y autorización, y no vuelve a salir", async () => {
    abrir("/perfil");
    const d = await dialogo();
    expect(within(d).getByText("Paso 1 de 4")).toBeTruthy();
    expect(document.activeElement?.textContent).toMatch(/te damos la bienvenida/i);

    fireEvent.click(within(d).getByRole("button", { name: "Siguiente" }));
    expect(within(d).getByRole("heading", { name: "Cómo funciona" })).toBeTruthy();
    expect(within(d).getByText(/calentamiento, reto y un bonus/i)).toBeTruthy();

    fireEvent.click(within(d).getByRole("button", { name: "Siguiente" }));
    fireEvent.change(within(d).getByLabelText("Entidad"), { target: { value: "Secretaría de Salud" } });
    fireEvent.change(within(d).getByLabelText("Canal de atención"), { target: { value: "telefonico" } });

    fireEvent.click(within(d).getByRole("button", { name: "Siguiente" }));
    const casilla = within(d).getByRole("checkbox", { name: /autorizo/i }) as HTMLInputElement;
    expect(casilla.checked).toBe(false);
    fireEvent.click(casilla);
    fireEvent.click(within(d).getByRole("button", { name: "Empezar" }));

    // Sigue a la pantalla pedida (Perfil), con la autorización ya registrada.
    expect(await screen.findByRole("heading", { level: 1, name: "Perfil" })).toBeTruthy();
    expect(screen.queryByRole("dialog")).toBeNull();
    const datos = leerBienvenida(ID);
    expect(datos).toMatchObject({ visto: true, entidad: "Secretaría de Salud", canal: "telefonico" });
    expect(datos.autorizado_en).not.toBeNull();
    const bloque = screen.getByRole("region", { name: "Autorización de datos" });
    expect(within(bloque).getByText("Autorizada")).toBeTruthy();

    // La segunda vez no aparece.
    cleanup();
    abrir("/perfil");
    expect(await screen.findByRole("heading", { level: 1, name: "Perfil" })).toBeTruthy();
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("«Saltar» la cierra, no vuelve a salir y deja la autorización pendiente en Perfil", async () => {
    abrir("/perfil");
    const d = await dialogo();
    fireEvent.click(within(d).getByRole("button", { name: "Saltar" }));

    expect(await screen.findByRole("heading", { level: 1, name: "Perfil" })).toBeTruthy();
    expect(leerBienvenida(ID)).toMatchObject({ visto: true, autorizado_en: null });
    const bloque = screen.getByRole("region", { name: "Autorización de datos" });
    expect(within(bloque).getByText("Pendiente")).toBeTruthy();

    // Se puede autorizar después desde Perfil.
    fireEvent.click(within(bloque).getByRole("button", { name: /autorizo el tratamiento/i }));
    expect(await within(bloque).findByText("Autorizada")).toBeTruthy();
    expect(leerBienvenida(ID).autorizado_en).not.toBeNull();
  });

  it("Esc equivale a «Saltar» y el foco queda atrapado en el diálogo", async () => {
    abrir("/perfil");
    const d = await dialogo();
    const saltar = within(d).getByRole("button", { name: "Saltar" });
    const siguiente = within(d).getByRole("button", { name: "Siguiente" });

    siguiente.focus();
    fireEvent.keyDown(siguiente, { key: "Tab" });
    expect(document.activeElement).toBe(saltar);
    fireEvent.keyDown(saltar, { key: "Tab", shiftKey: true });
    expect(document.activeElement).toBe(siguiente);

    fireEvent.keyDown(d, { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(leerBienvenida(ID).visto).toBe(true);
  });

  it("«Ver de nuevo la bienvenida» en Perfil la vuelve a mostrar", async () => {
    localStorage.setItem(claveBienvenida(ID), JSON.stringify({ visto: true }));
    abrir("/perfil");
    const bloque = await screen.findByRole("region", { name: "Autorización de datos" });
    fireEvent.click(within(bloque).getByRole("button", { name: "Ver de nuevo la bienvenida" }));
    expect(await dialogo()).toBeTruthy();
  });

  it("el admin no la ve", async () => {
    abrir("/panel", "admin");
    expect(await screen.findByRole("heading", { level: 1, name: /panel/i })).toBeTruthy();
    expect(screen.queryByRole("dialog", { name: /bienvenida/i })).toBeNull();
  });
});

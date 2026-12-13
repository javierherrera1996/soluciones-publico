// @vitest-environment jsdom
// Bienvenida y paso «Tu registro»: exige la casilla, guarda con PUT /v1/yo/registro, «Ahora no» lo deja pendiente
// (y vuelve la próxima vez), Perfil autoriza y retira, y el admin no la ve.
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
import { constanciaMock, reiniciarMockRegistro } from "../../mocks/registro";
import { ajustesBienvenida, claveBienvenida, leerBienvenida, reiniciarMemoriaBienvenida } from "./almacen";

const servidor = setupServer(...manejadores);
const ID = yoUsuario.perfil.id;

beforeAll(() => servidor.listen());
beforeEach(() => {
  localStorage.clear();
  reiniciarMockRegistro();
  reiniciarMemoriaBienvenida();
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

async function irAlRegistro() {
  const d = await dialogo();
  fireEvent.click(within(d).getByRole("button", { name: "Siguiente" }));
  fireEvent.click(within(d).getByRole("button", { name: "Siguiente" }));
  expect(within(d).getByRole("heading", { name: "Tu registro" })).toBeTruthy();
  return d;
}

describe("Bienvenida y «Tu registro»", () => {
  it("recorre los 3 pasos; «Empezar» exige la casilla y guarda nombre, entidad, canal y autorización en la API", async () => {
    abrir("/perfil");
    const d = await dialogo();
    expect(within(d).getByText("Paso 1 de 3")).toBeTruthy();
    expect(document.activeElement?.textContent).toMatch(/te damos la bienvenida/i);
    fireEvent.click(within(d).getByRole("button", { name: "Siguiente" }));
    expect(within(d).getByRole("heading", { name: "Cómo funciona" })).toBeTruthy();
    fireEvent.click(within(d).getByRole("button", { name: "Siguiente" }));
    expect(within(d).getByRole("heading", { name: "Tu registro" })).toBeTruthy();

    // El nombre viene del perfil y se puede editar; el texto completo está a un clic.
    const nombre = within(d).getByLabelText("Tu nombre") as HTMLInputElement;
    expect(nombre.value).toBe(yoUsuario.perfil.nombre);
    fireEvent.change(nombre, { target: { value: "Laura M. Gómez" } });
    fireEvent.change(within(d).getByLabelText("Entidad"), { target: { value: "Secretaría de Salud" } });
    fireEvent.change(within(d).getByLabelText("Canal de atención"), { target: { value: "telefonico" } });
    expect(within(d).getByText("Ver texto completo")).toBeTruthy();
    expect(within(d).getByText(/Ley 1581/)).toBeTruthy();

    const casilla = within(d).getByRole("checkbox", { name: /autorizo/i }) as HTMLInputElement;
    expect(casilla.checked).toBe(false);
    fireEvent.click(within(d).getByRole("button", { name: "Empezar" }));
    expect(await within(d).findByText(/para completar tu registro marca la casilla/i)).toBeTruthy();
    expect(constanciaMock).toHaveLength(0);

    fireEvent.click(casilla);
    fireEvent.click(within(d).getByRole("button", { name: "Empezar" }));

    // Sigue a la pantalla pedida (Perfil), con el registro guardado en la API.
    expect(await screen.findByRole("heading", { level: 1, name: "Perfil" })).toBeTruthy();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(constanciaMock.map((f) => f.acepta)).toEqual([true]);
    const bloque = await screen.findByRole("region", { name: "Autorización de datos" });
    expect(within(bloque).getByText(/Autorizada/)).toBeTruthy();
    const misDatos = screen.getByRole("region", { name: "Mis datos" });
    expect((within(misDatos).getByLabelText("Tu nombre") as HTMLInputElement).value).toBe("Laura M. Gómez");
    expect((within(misDatos).getByLabelText("Entidad") as HTMLSelectElement).value).toBe("Secretaría de Salud");

    // La segunda vez no aparece: el registro está completo.
    cleanup();
    abrir("/perfil");
    expect(await screen.findByRole("heading", { level: 1, name: "Perfil" })).toBeTruthy();
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("«Ahora no» deja el registro pendiente, sigue a la pantalla y la bienvenida vuelve la próxima vez en «Tu registro»", async () => {
    abrir("/perfil");
    const d = await irAlRegistro();
    fireEvent.click(within(d).getByRole("button", { name: "Ahora no" }));

    expect(await screen.findByRole("heading", { level: 1, name: "Perfil" })).toBeTruthy();
    expect(constanciaMock).toHaveLength(0);
    expect(leerBienvenida(ID)).toMatchObject({ visto: true, pospuesta: true });
    const bloque = await screen.findByRole("region", { name: "Autorización de datos" });
    expect(within(bloque).getByText("Pendiente")).toBeTruthy();

    // Próxima visita (la app se vuelve a abrir): la bienvenida vuelve, directo a «Tu registro».
    cleanup();
    reiniciarMemoriaBienvenida();
    abrir("/perfil");
    const otra = await dialogo();
    expect(within(otra).getByText("Paso 3 de 3")).toBeTruthy();
    expect(within(otra).getByRole("heading", { name: "Tu registro" })).toBeTruthy();
  });

  it("«Saltar» en la intro lleva al registro; Esc equivale a «Ahora no» y el foco queda atrapado", async () => {
    abrir("/perfil");
    const d = await dialogo();
    const saltar = within(d).getByRole("button", { name: "Saltar" });
    const siguiente = within(d).getByRole("button", { name: "Siguiente" });
    siguiente.focus();
    fireEvent.keyDown(siguiente, { key: "Tab" });
    expect(document.activeElement).toBe(saltar);
    fireEvent.keyDown(saltar, { key: "Tab", shiftKey: true });
    expect(document.activeElement).toBe(siguiente);

    fireEvent.click(saltar);
    expect(within(d).getByRole("heading", { name: "Tu registro" })).toBeTruthy();
    fireEvent.keyDown(d, { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(leerBienvenida(ID).pospuesta).toBe(true);
  });

  it("en Perfil se autoriza y se retira; cada cambio agrega una fila a la constancia", async () => {
    localStorage.setItem(claveBienvenida(ID), JSON.stringify({ visto: true }));
    abrir("/sesion");
    const d = await dialogo();
    fireEvent.click(within(d).getByRole("button", { name: "Ahora no" }));
    cleanup();
    abrir("/perfil");
    const bloque = await screen.findByRole("region", { name: "Autorización de datos" });
    fireEvent.click(within(bloque).getByRole("button", { name: /autorizo el tratamiento/i }));
    expect(await within(bloque).findByText(/Autorizada/)).toBeTruthy();
    fireEvent.click(within(bloque).getByRole("button", { name: "Retirar autorización" }));
    expect(await within(bloque).findByText("Retirada")).toBeTruthy();
    expect(constanciaMock.map((f) => f.acepta)).toEqual([true, false]);
  });

  it("«Ver de nuevo la bienvenida» en Perfil la vuelve a mostrar desde el paso 1", async () => {
    localStorage.setItem(claveBienvenida(ID), JSON.stringify({ visto: true }));
    abrir("/sesion");
    fireEvent.click(within(await dialogo()).getByRole("button", { name: "Ahora no" }));
    cleanup();
    abrir("/perfil");
    const bloque = await screen.findByRole("region", { name: "Autorización de datos" });
    fireEvent.click(within(bloque).getByRole("button", { name: "Ver de nuevo la bienvenida" }));
    expect(within(await dialogo()).getByText("Paso 1 de 3")).toBeTruthy();
  });

  it("el admin no la ve", async () => {
    abrir("/panel", "admin");
    expect(await screen.findByRole("heading", { level: 1, name: /panel/i })).toBeTruthy();
    expect(screen.queryByRole("dialog", { name: /bienvenida/i })).toBeNull();
  });
});

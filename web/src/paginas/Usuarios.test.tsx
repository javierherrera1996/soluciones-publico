// @vitest-environment jsdom
import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import perfilDemo from "../../../contratos/ejemplos/perfil.demo.json";
import { apiFalsa, BASE, cuerpoError, manejadoresAdmin, montar } from "../admin/pruebas";
import { MENSAJE_DEMO } from "../admin/usuarios";
import type { Perfil } from "../lib/tipos";
import { Usuarios } from "./Usuarios";

const servidor = setupServer(...manejadoresAdmin);
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
beforeEach(() => apiFalsa.reiniciar());
afterEach(() => {
  servidor.resetHandlers();
  cleanup();
});
afterAll(() => servidor.close());

/** Fila de la tabla de una persona. */
function fila(nombre: string): HTMLElement {
  const celda = screen.getByText(nombre, { selector: "strong" });
  return celda.closest("tr") as HTMLElement;
}

async function abrirLista(perfil?: Perfil) {
  montar(<Usuarios />, { perfil });
  await screen.findByText("Laura Gómez", { selector: "strong" });
}

const nombresEnLista = () => screen.queryAllByRole("row").slice(1).map((f) => within(f).getByText(/.+/, { selector: "strong" }).textContent);

describe("A2 · Usuarios", () => {
  it("muestra la carga y luego la lista de la API con el conteo en las pestañas", async () => {
    montar(<Usuarios />);
    expect(screen.getByText("Cargando personas…")).toBeTruthy();

    await screen.findByText("Laura Gómez", { selector: "strong" });
    expect(apiFalsa.pedidos[0].search).toBe("");
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Usuarios");
    expect(screen.getByRole("tab", { name: "Todos · 3" }).getAttribute("aria-selected")).toBe("true");
    expect(screen.getByRole("tab", { name: "Admin · 1" }).getAttribute("aria-selected")).toBe("false");
    expect(screen.getByRole("tab", { name: "Usuarios · 2" })).toBeTruthy();

    const laura = within(fila("Laura Gómez"));
    expect(laura.getByText("laura.gomez@ejemplo.test")).toBeTruthy();
    expect(laura.getByText("Secretaría de Movilidad")).toBeTruthy();
    expect(laura.getByText("Usuario")).toBeTruthy();
    expect(laura.getByText("12 días")).toBeTruthy();
    expect(laura.getByText("Hoy")).toBeTruthy();
    expect(within(fila("Andrés Pérez")).getByText("Ayer")).toBeTruthy();

    const marta = within(fila("Marta Ruiz"));
    expect(marta.getByText("Admin")).toBeTruthy();
    expect(marta.getByText("Nunca")).toBeTruthy();
    expect(marta.getByText("Sin racha")).toBeTruthy();
    expect(screen.getByText(/Quien entra por primera vez queda como usuario/)).toBeTruthy();
  });

  it("filtra por rol con las pestañas, también con las flechas", async () => {
    await abrirLista();

    fireEvent.click(screen.getByRole("tab", { name: "Admin · 1" }));
    await waitFor(() => expect(nombresEnLista()).toEqual(["Marta Ruiz"]));
    expect(apiFalsa.pedidos.at(-1)?.searchParams.get("rol")).toBe("admin");
    const admin = screen.getByRole("tab", { name: "Admin · 1" });
    expect(admin.getAttribute("aria-selected")).toBe("true");
    expect(screen.getByRole("tabpanel").getAttribute("aria-labelledby")).toBe(admin.id);

    fireEvent.keyDown(admin, { key: "ArrowRight" });
    await waitFor(() => expect(nombresEnLista()).toEqual(["Laura Gómez", "Andrés Pérez"]));
    expect(apiFalsa.pedidos.at(-1)?.searchParams.get("rol")).toBe("usuario");
    expect(document.activeElement).toBe(screen.getByRole("tab", { name: "Usuarios · 2" }));
    // El conteo no cambia con el filtro.
    expect(screen.getByRole("tab", { name: "Todos · 3" })).toBeTruthy();
  });

  it("busca por nombre o correo después de una espera corta, sin pedir en cada tecla", async () => {
    await abrirLista();
    const buscador = screen.getByRole("searchbox", { name: "Buscar por nombre o correo" });

    fireEvent.change(buscador, { target: { value: "l" } });
    fireEvent.change(buscador, { target: { value: "la" } });
    fireEvent.change(buscador, { target: { value: "lau" } });
    await waitFor(() => expect(nombresEnLista()).toEqual(["Laura Gómez"]));
    const busquedas = apiFalsa.pedidos.map((u) => u.searchParams.get("q")).filter(Boolean);
    expect(busquedas).toEqual(["lau"]);

    fireEvent.change(buscador, { target: { value: "perez@ejemplo" } });
    await waitFor(() => expect(nombresEnLista()).toEqual(["Andrés Pérez"]));

    fireEvent.change(buscador, { target: { value: "zzz" } });
    expect(await screen.findByText("Nadie coincide con la búsqueda")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Borrar la búsqueda" }));
    await waitFor(() => expect(nombresEnLista()).toHaveLength(3));
    expect((buscador as HTMLInputElement).value).toBe("");
  });

  it("cambia el rol después de confirmar, refresca la lista y el conteo y avisa", async () => {
    await abrirLista();
    const boton = within(fila("Laura Gómez")).getByRole("button", { name: "Cambiar rol de Laura Gómez" });
    fireEvent.click(boton);

    const dialogo = screen.getByRole("dialog", { name: "¿Cambiar a Laura Gómez a admin?" });
    expect(document.activeElement).toBe(within(dialogo).getByRole("button", { name: "Cancelar" }));
    expect(apiFalsa.cambios).toHaveLength(0);
    fireEvent.click(within(dialogo).getByRole("button", { name: "Sí, cambiar a admin" }));

    expect(await screen.findByText("¡Listo! Laura Gómez ahora es admin.")).toBeTruthy();
    expect(apiFalsa.cambios).toEqual([{ id: "1f0c6c1e-7a52-4c1b-9d8e-2b6a1d3c4e5f", cuerpo: { rol: "admin" } }]);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByRole("tab", { name: "Admin · 2" })).toBeTruthy();
    expect(screen.getByRole("tab", { name: "Usuarios · 1" })).toBeTruthy();
    expect(within(fila("Laura Gómez")).getByText("Admin")).toBeTruthy();
    // El foco vuelve al botón de la fila.
    expect(document.activeElement).toBe(within(fila("Laura Gómez")).getByRole("button", { name: /Cambiar rol/ }));

    fireEvent.click(screen.getByRole("button", { name: "Cerrar aviso" }));
    expect(screen.queryByText("¡Listo! Laura Gómez ahora es admin.")).toBeNull();
  });

  it("de admin a usuario también pregunta antes", async () => {
    apiFalsa.personas.push({
      perfil: { ...apiFalsa.personas[1].perfil, id: "9d8c7b6a-5f4e-4d3c-8b2a-1f0e9d8c7b6a", nombre: "Sofía Lara", correo: "sofia.lara@ejemplo.test" },
      racha: null,
      ultima_practica: null,
    });
    await abrirLista();
    fireEvent.click(screen.getByRole("button", { name: "Cambiar rol de Sofía Lara" }));
    const dialogo = screen.getByRole("dialog", { name: "¿Cambiar a Sofía Lara a usuario?" });
    fireEvent.click(within(dialogo).getByRole("button", { name: "Sí, cambiar a usuario" }));
    expect(await screen.findByText("¡Listo! Sofía Lara ahora es usuario.")).toBeTruthy();
    expect(apiFalsa.cambios.at(-1)?.cuerpo).toEqual({ rol: "usuario" });
  });

  it("Cancelar o Escape cierran sin cambiar nada y devuelven el foco", async () => {
    await abrirLista();
    const boton = screen.getByRole("button", { name: "Cambiar rol de Andrés Pérez" });

    fireEvent.click(boton);
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Cancelar" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.activeElement).toBe(boton);

    fireEvent.click(boton);
    fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(apiFalsa.cambios).toHaveLength(0);
  });

  it("muestra el SIN_PERMISO de la cuenta demo de admin y no deja reintentar", async () => {
    servidor.use(
      http.patch(`${BASE}/v1/admin/usuarios/:id`, () => HttpResponse.json(cuerpoError("SIN_PERMISO", MENSAJE_DEMO), { status: 403 })),
    );
    await abrirLista(perfilDemo as Perfil);
    fireEvent.click(screen.getByRole("button", { name: "Cambiar rol de Laura Gómez" }));
    fireEvent.click(screen.getByRole("button", { name: "Sí, cambiar a admin" }));

    const alerta = await screen.findByRole("alert");
    expect(alerta.textContent).toBe("La cuenta demo solo puede mirar, no cambiar.");
    const dialogo = screen.getByRole("dialog");
    expect(within(dialogo).queryByRole("button", { name: /Sí, cambiar|Reintentar/ })).toBeNull();
    const cerrar = within(dialogo).getByRole("button", { name: "Cerrar" });
    expect(document.activeElement).toBe(cerrar);
    fireEvent.click(cerrar);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(within(fila("Laura Gómez")).getByText("Usuario")).toBeTruthy();
  });

  it("si la persona ya no existe (NO_ENCONTRADO), lo dice y refresca la lista", async () => {
    await abrirLista();
    // Alguien la borró después de cargar la lista.
    apiFalsa.personas = apiFalsa.personas.filter((u) => u.perfil.nombre !== "Andrés Pérez");
    const pedidosAntes = apiFalsa.pedidos.length;

    fireEvent.click(screen.getByRole("button", { name: "Cambiar rol de Andrés Pérez" }));
    fireEvent.click(screen.getByRole("button", { name: "Sí, cambiar a admin" }));
    expect((await screen.findByRole("alert")).textContent).toBe("No encontramos a esa persona.");
    await waitFor(() => expect(apiFalsa.pedidos.length).toBeGreaterThan(pedidosAntes));

    fireEvent.click(screen.getByRole("button", { name: "Cerrar" }));
    await waitFor(() => expect(screen.queryByText("Andrés Pérez", { selector: "strong" })).toBeNull());
    expect(screen.getByRole("tab", { name: "Todos · 2" })).toBeTruthy();
  });

  it("la fila de quien mira no ofrece cambiar su propio rol", async () => {
    await abrirLista();
    const marta = within(fila("Marta Ruiz"));
    expect(marta.getByText("Tú")).toBeTruthy();
    expect(marta.getByText("Es tu cuenta")).toBeTruthy();
    expect(marta.queryByRole("button")).toBeNull();
    expect(screen.getAllByRole("button", { name: /^Cambiar rol de/ }).map((b) => b.getAttribute("aria-label"))).toEqual([
      "Cambiar rol de Laura Gómez",
      "Cambiar rol de Andrés Pérez",
    ]);
  });

  it("muestra el error de carga y deja reintentar", async () => {
    servidor.use(
      http.get(`${BASE}/v1/admin/usuarios`, () => HttpResponse.json({ detail: "boom" }, { status: 500 })),
    );
    montar(<Usuarios />);
    const alerta = await screen.findByRole("alert");
    expect(within(alerta).getByRole("heading", { name: "No pudimos cargar la lista" })).toBeTruthy();
    expect(alerta.textContent).toContain("Algo salió mal de nuestro lado.");

    servidor.resetHandlers();
    fireEvent.click(within(alerta).getByRole("button", { name: "Reintentar" }));
    expect(await screen.findByText("Laura Gómez", { selector: "strong" })).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

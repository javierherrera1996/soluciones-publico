// @vitest-environment jsdom
import { cleanup, screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { apiFalsa, BASE, cuerpoError, manejadoresAdmin, montar } from "../admin/pruebas";
import { Panel } from "./Panel";

const servidor = setupServer(...manejadoresAdmin);
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
beforeEach(() => apiFalsa.reiniciar());
afterEach(() => {
  servidor.resetHandlers();
  cleanup();
});
afterAll(() => servidor.close());

describe("A1 · Panel", () => {
  it("lleva a Personas con el conteo de usuarios y admins", async () => {
    montar(<Panel />, { ruta: "/panel" });
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Panel");
    const tarjeta = screen.getByRole("region", { name: "Personas" });
    expect(within(tarjeta).getByText("Contando personas…")).toBeTruthy();

    expect(await within(tarjeta).findByText("3 personas en total", { exact: false })).toBeTruthy();
    expect(within(tarjeta).getByText("usuarios").nextElementSibling?.textContent).toBe("2");
    expect(within(tarjeta).getByText("admin").nextElementSibling?.textContent).toBe("1");
    expect(within(tarjeta).getByRole("link", { name: "Ver personas y roles" }).getAttribute("href")).toBe("/usuarios");
    expect(apiFalsa.pedidos.map((u) => u.search)).toEqual([""]);
  });

  it("si el conteo falla, el acceso sigue ahí", async () => {
    servidor.use(
      http.get(`${BASE}/v1/admin/usuarios`, () => HttpResponse.json(cuerpoError("SIN_PERMISO", "Tu rol no permite hacer esto."), { status: 403 })),
    );
    montar(<Panel />, { ruta: "/panel" });
    const tarjeta = screen.getByRole("region", { name: "Personas" });
    expect(await within(tarjeta).findByText("Mira quién entra y cambia su rol.")).toBeTruthy();
    expect(within(tarjeta).getByRole("link", { name: "Ver personas y roles" })).toBeTruthy();
  });
});

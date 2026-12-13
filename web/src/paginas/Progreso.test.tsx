// @vitest-environment jsdom
// Mi progreso (agente T, SPEC §8.5): tres anillos por dimensión con sus habilidades, contra los manejadores de MSW.
import { cleanup, screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";
import dominio from "../../../contratos/ejemplos/dominio_dimensiones.json";
import { manejadores } from "../../mocks/manejadores";
import { abrirApp } from "../practica/pruebas-utiles";

const servidor = setupServer(...manejadores);
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
afterEach(() => {
  cleanup();
  servidor.resetHandlers();
});
afterAll(() => servidor.close());

describe("Mi progreso", () => {
  it("muestra un anillo por dimensión con su porcentaje y las habilidades con su nivel", async () => {
    abrirApp("/progreso");
    expect(await screen.findByRole("heading", { level: 1, name: "Mi progreso" })).toBeTruthy();
    const dimensiones = await screen.findByRole("list", { name: "Dimensiones" });
    const tarjetas = within(dimensiones).getAllByRole("listitem", { name: /^(Técnicas|Socioemocionales|Estratégicas)$/ });
    expect(tarjetas.map((t) => t.getAttribute("aria-labelledby"))).toEqual([
      "dimension-tecnica",
      "dimension-socioemocional",
      "dimension-estrategica",
    ]);

    const tecnica = dominio.dimensiones[0];
    const porcentaje = `${Math.round(tecnica.avance * 100)} %`;
    expect(screen.getByRole("img", { name: `Técnicas: ${porcentaje} de avance` })).toBeTruthy();

    const habilidades = within(screen.getByRole("list", { name: "Habilidades técnicas" }));
    for (const h of tecnica.habilidades) {
      expect(habilidades.getByText(h.nombre)).toBeTruthy();
      expect(habilidades.getByRole("progressbar", { name: h.nombre }).getAttribute("aria-valuenow")).toBe(String(Math.round(h.p_dominio * 100)));
    }
    expect(habilidades.getAllByText(/Aprendiendo|En camino|Dominada/).length).toBe(tecnica.habilidades.length);
    // Dice qué refuerza hoy la sesión, y que no sirve para evaluar.
    expect(screen.getByRole("note").textContent).toMatch(/estratégicas|técnicas|socioemocionales/);
    expect(screen.getByText(/no sirve para evaluarte/)).toBeTruthy();
  });

  it("está en el menú del usuario: 5 destinos abajo y 4 en la barra lateral, con Perfil junto al avatar", async () => {
    abrirApp("/progreso");
    await screen.findByRole("heading", { level: 1, name: "Mi progreso" });
    const [lateral, inferior] = screen.getAllByRole("navigation", { name: "Principal" });
    expect(within(lateral).getAllByRole("link").map((a) => a.textContent)).toEqual(["Hoy", "Practicar", "Progreso", "Pregúntale"]);
    expect(within(inferior).getAllByRole("link").map((a) => a.textContent)).toEqual(["Hoy", "Practicar", "Progreso", "Pregúntale", "Perfil"]);
    for (const menu of [lateral, inferior]) {
      expect(within(menu).getByRole("link", { name: "Progreso" }).className).toContain("active");
      expect(within(menu).getByRole("link", { name: "Hoy" }).getAttribute("href")).toBe("/sesion?vista=resumen");
    }
  });

  it("si la API falla, lo dice", async () => {
    servidor.use(
      http.get("*/v1/yo/dominio", () =>
        HttpResponse.json({ error: { codigo: "NO_DISPONIBLE", mensaje: "El servicio no está disponible.", reintentable: false } }, { status: 503 }),
      ),
    );
    abrirApp("/progreso");
    expect(await screen.findByRole("heading", { name: "No pudimos cargar tu progreso" })).toBeTruthy();
  });
});

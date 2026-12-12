// @vitest-environment jsdom
import { cleanup, fireEvent, screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";
import estadoJuego from "../../../contratos/ejemplos/estado_juego.json";
import { manejadores } from "../../mocks/manejadores";
import { abrirApp } from "../practica/pruebas-utiles";

const servidor = setupServer(...manejadores);
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
afterEach(() => {
  cleanup();
  servidor.resetHandlers();
});
afterAll(() => servidor.close());

describe("07 · Perfil", () => {
  it("muestra nombre, entidad, racha y XP de /v1/yo y /v1/juego", async () => {
    servidor.use(http.get("*/v1/juego", () => HttpResponse.json({ ...estadoJuego, racha: 13, xp_total: 18400 })));
    abrirApp("/perfil");
    expect(await screen.findByRole("heading", { level: 2, name: "Laura Gómez" })).toBeTruthy();
    expect(screen.getByText("Secretaría de Movilidad")).toBeTruthy();
    const progreso = screen.getByRole("region", { name: "Tu progreso" });
    // Primero llega la racha de /v1/yo (12) y luego la de /v1/juego (13).
    expect(await within(progreso).findByText("13 días")).toBeTruthy();
    expect(within(progreso).getByText("18.400 XP")).toBeTruthy();
    expect(within(progreso).getByText("310 XP")).toBeTruthy();
    expect(within(progreso).getByText("Plata")).toBeTruthy();
  });

  it("avisa en español si no puede cargar el progreso", async () => {
    servidor.use(
      http.get(
        "*/v1/juego",
        () => HttpResponse.json({ error: { codigo: "SIN_PERMISO", mensaje: "Tu rol no permite hacer esto.", reintentable: false } }, { status: 403 }),
        { once: true },
      ),
    );
    abrirApp("/perfil");
    expect(await screen.findByText("No pudimos cargar tu progreso")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    expect(await screen.findByText("12 días")).toBeTruthy();
  });
});

// @vitest-environment jsdom
import { cleanup, fireEvent, screen, within } from "@testing-library/react";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { manejadores } from "../../mocks/manejadores";
import { faseRespiracion, segundosParaApi } from "../pausa/pasos";
import { abrirApp } from "../practica/pruebas-utiles";
import { novedades, type Foto } from "./Celebraciones";
import { reiniciarGamificacion } from "./mocks";

const servidor = setupServer(...manejadores);
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
beforeEach(() => reiniciarGamificacion());
afterEach(() => {
  cleanup();
  servidor.resetHandlers();
});
afterAll(() => servidor.close());

const foto = (cambios: Partial<Foto> = {}): Foto => ({ xp_total: 100, nivel: 2, racha: 3, meta_cumplida: false, dia: "2026-12-12", ...cambios });

describe("celebraciones (HAC-39)", () => {
  it("celebra solo lo nuevo frente a lo último que la persona vio", () => {
    expect(novedades(null, foto())).toEqual({ xp: 0, rachaSube: false, metaCumplida: false, nivelNuevo: null });
    expect(novedades(foto(), foto({ xp_total: 115, racha: 4, nivel: 3, meta_cumplida: true }))).toEqual({
      xp: 15, rachaSube: true, metaCumplida: true, nivelNuevo: 3,
    });
    expect(novedades(foto({ meta_cumplida: true }), foto({ meta_cumplida: true })).metaCumplida).toBe(false);
    expect(novedades(foto({ meta_cumplida: true, dia: "2026-12-11" }), foto({ meta_cumplida: true })).metaCumplida).toBe(true);
  });

  it("la respiración 4-4-4 y la duración que se manda a la API", () => {
    expect([0, 3, 4, 8, 11, 12].map((t) => faseRespiracion(t))).toEqual([
      { fase: "inhala", cuenta: 4 }, { fase: "inhala", cuenta: 1 }, { fase: "sosten", cuenta: 4 },
      { fase: "exhala", cuenta: 4 }, { fase: "exhala", cuenta: 1 }, { fase: "inhala", cuenta: 4 },
    ]);
    expect([2_000, 80_400, 900_000].map(segundosParaApi)).toEqual([10, 80, 600]);
  });
});

describe("04 · Liga (HAC-41)", () => {
  it("muestra el grupo con los jugadores de ejemplo marcados, el marcador y la encuesta voluntaria", async () => {
    abrirApp("/liga");
    const tabla = await screen.findByRole("list", { name: "Tabla del grupo" });
    expect(within(tabla).getAllByText("jugador de ejemplo")).toHaveLength(19);
    expect(within(tabla).getByText("Tú")).toBeTruthy();
    expect((await screen.findAllByRole("link", { name: /Racha de 3 días, 107 XP/ })).length).toBeGreaterThan(0);

    const encuesta = await screen.findByRole("region", { name: "¿Cómo te sientes en tu trabajo?" });
    const enviar = within(encuesta).getByRole("button", { name: "Enviar" }) as HTMLButtonElement;
    expect(enviar.disabled).toBe(true);
    fireEvent.click(within(encuesta).getAllByRole("radio", { name: /4/ })[0]);
    fireEvent.click(enviar);
    expect(await screen.findByText("¡Gracias!")).toBeTruthy();
  });

  it("quien no quiere aparecer sale de la liga (D23)", async () => {
    abrirApp("/liga");
    fireEvent.click(await screen.findByRole("switch"));
    expect(await screen.findByRole("heading", { name: "No apareces en la liga" })).toBeTruthy();
  });
});

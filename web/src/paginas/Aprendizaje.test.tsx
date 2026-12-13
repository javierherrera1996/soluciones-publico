// @vitest-environment jsdom
import { cleanup, fireEvent, screen, within } from "@testing-library/react";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";
import { montar } from "../admin/pruebas";
import { manejadoresPanel } from "../panel/mocks";
import { Aprendizaje } from "./Aprendizaje";

const servidor = setupServer(...manejadoresPanel);
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
afterEach(() => {
  servidor.resetHandlers();
  cleanup();
});
afterAll(() => servidor.close());

describe("A · Aprendizaje (HAC-44)", () => {
  it("arriba van los 4 indicadores oficiales con valor, denominador, período y estado", async () => {
    montar(<Aprendizaje />, { ruta: "/admin/aprendizaje" });
    const fila = await screen.findByRole("region", { name: "Indicadores oficiales del reto" });
    const tarjetas = within(fila).getAllByRole("listitem");
    expect(tarjetas.map((t) => t.querySelector(".tile-etiqueta")?.textContent)).toEqual([
      "Uso activo mensual",
      "Recordación a 3 meses",
      "Cuidadores recurrentes",
      "Satisfacción laboral, antes y después",
    ]);
    expect(within(tarjetas[0]).getByText("89,2 %")).toBeTruthy();
    expect(within(tarjetas[0]).getByText("182 de 204 personas habilitadas")).toBeTruthy();
    expect(within(tarjetas[0]).getByText("Últimos 30 días")).toBeTruthy();
    expect(within(tarjetas[2]).getByText("Definición propuesta, por acordar con la Secretaría.")).toBeTruthy();
    expect(within(tarjetas[3]).getByText("+0,15 puntos")).toBeTruthy();
    for (const t of tarjetas) expect(within(t).getByText("Datos sintéticos de demostración")).toBeTruthy();
    expect(screen.getByRole("note").textContent).toContain("Datos sintéticos de demostración");
    expect(screen.getByRole("heading", { name: "Motor adaptativo contra orden fijo" })).toBeTruthy();
  });

  it("solo con personas reales: grupo pequeño y pendiente de medir", async () => {
    montar(<Aprendizaje />, { ruta: "/admin/aprendizaje" });
    await screen.findByRole("region", { name: "Indicadores oficiales del reto" });
    fireEvent.change(screen.getByLabelText("Datos"), { target: { value: "excluir" } });
    const fila = await screen.findByRole("region", { name: "Indicadores oficiales del reto" });
    expect(await within(fila).findAllByText("Pendiente de medir")).toHaveLength(3);
    expect(within(fila).getByText("grupo pequeño")).toBeTruthy();
    expect(screen.queryByRole("note")).toBeNull();
  });
});

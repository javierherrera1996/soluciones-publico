// @vitest-environment jsdom
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import ejemplo from "../../../../contratos/ejemplos/uso_ia_hoy.json";
import { nivelUso, TarjetaMedidor } from "./MedidorUso";

describe("Medidor de uso de la IA", () => {
  afterEach(cleanup);

  it("dice el gasto frente al tope, con role=meter y el desglose por tarea", () => {
    render(<TarjetaMedidor uso={ejemplo} />);
    const medidor = screen.getByRole("meter", { name: "Gasto de hoy frente al tope diario" });
    expect(medidor.getAttribute("aria-valuenow")).toBe(String(ejemplo.gasto_usd));
    expect(medidor.getAttribute("aria-valuemax")).toBe(String(ejemplo.tope_usd));
    expect(screen.getByText("Dentro del tope")).toBeTruthy();
    const filas = within(screen.getByRole("table")).getAllByRole("row");
    expect(filas).toHaveLength(ejemplo.por_tarea.length + 1);
    expect(screen.getByRole("rowheader", { name: "Pregúntale a la IA" })).toBeTruthy();
  });

  it("marca en texto cuando está cerca del tope o lo alcanzó", () => {
    expect(nivelUso(1, 5)).toBe("normal");
    expect(nivelUso(4, 5)).toBe("alto");
    expect(nivelUso(5, 5)).toBe("agotado");
    expect(nivelUso(0, 0)).toBe("agotado");
    render(<TarjetaMedidor uso={{ ...ejemplo, gasto_usd: 5.2 }} />);
    expect(screen.getByText(/Tope alcanzado/)).toBeTruthy();
  });
});

// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { SelectorTema } from "./SelectorTema";
import { CLAVE_TEMA, iniciarTema } from "./tema";

const marcada = (nombre: RegExp) => (screen.getByRole("radio", { name: nombre }) as HTMLInputElement).checked;

afterEach(() => {
  cleanup();
  localStorage.clear();
  delete document.documentElement.dataset.tema;
});

describe("SelectorTema", () => {
  it("por defecto sigue al dispositivo (claro si no hay preferencia del sistema)", () => {
    iniciarTema();
    render(<SelectorTema />);
    expect(marcada(/como el dispositivo/i)).toBe(true);
    expect(document.documentElement.dataset.tema).toBe("claro");
  });

  it("al elegir oscuro lo aplica y lo recuerda; al volver al dispositivo lo olvida", () => {
    render(<SelectorTema />);
    fireEvent.click(screen.getByRole("radio", { name: /oscuro/i }));
    expect(document.documentElement.dataset.tema).toBe("oscuro");
    expect(localStorage.getItem(CLAVE_TEMA)).toBe("oscuro");

    fireEvent.click(screen.getByRole("radio", { name: /como el dispositivo/i }));
    expect(localStorage.getItem(CLAVE_TEMA)).toBeNull();
    expect(document.documentElement.dataset.tema).toBe("claro");
  });

  it("lee la elección guardada al abrir", () => {
    localStorage.setItem(CLAVE_TEMA, "oscuro");
    iniciarTema();
    render(<SelectorTema />);
    expect(marcada(/oscuro/i)).toBe(true);
    expect(document.documentElement.dataset.tema).toBe("oscuro");
  });
});

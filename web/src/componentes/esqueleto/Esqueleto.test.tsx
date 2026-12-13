// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { Esqueleto } from "./Esqueleto";

describe("Esqueleto de carga", () => {
  afterEach(cleanup);

  it("anuncia qué se carga con role=status y deja la silueta oculta al lector", () => {
    const { container } = render(<Esqueleto texto="Cargando tu progreso…" forma="tarjetas" cuantos={4} />);
    const estado = screen.getByRole("status");
    expect(estado.getAttribute("aria-busy")).toBe("true");
    expect(screen.getByText("Cargando tu progreso…")).toBeTruthy();
    expect(container.querySelectorAll(".esqueleto-tarjeta")).toHaveLength(4);
    expect(container.querySelector(".esqueleto-rejilla")?.getAttribute("aria-hidden")).toBe("true");
  });

  it("tiene formas de lista, tabla y héroe", () => {
    const { container, rerender } = render(<Esqueleto forma="lista" cuantos={3} />);
    expect(container.querySelectorAll(".esqueleto-lista li")).toHaveLength(3);
    rerender(<Esqueleto forma="tabla" cuantos={2} />);
    expect(container.querySelectorAll(".esqueleto-fila")).toHaveLength(2);
    rerender(<Esqueleto forma="heroe" />);
    expect(container.querySelector(".esqueleto-tarjeta--heroe")).toBeTruthy();
    expect(screen.getByText("Cargando…")).toBeTruthy();
  });
});

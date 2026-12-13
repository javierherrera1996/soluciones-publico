// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { consejosHechos, estadoConsejos, marcarConsejo, mostrarConsejos } from "./consejos";
import { PanelConsejos } from "./PanelConsejos";

const USUARIO = "persona-ejemplo";
const HOY = new Date("2026-12-13T15:00:00Z");

function montar(entorno = { permiso: "default", instalada: false }, ahora = HOY) {
  return render(
    <MemoryRouter>
      <PanelConsejos usuario={USUARIO} ahora={ahora} entorno={entorno} />
    </MemoryRouter>,
  );
}

describe("Panel de consejos de la primera semana", () => {
  beforeEach(() => localStorage.clear());
  afterEach(cleanup);

  it("cuenta lo hecho desde el estado real y lo guardado: «Primeros pasos · 2 de 6»", () => {
    estadoConsejos(USUARIO, HOY);
    marcarConsejo(USUARIO, "preguntar_ia");
    montar({ permiso: "granted", instalada: false });
    expect(screen.getByRole("heading", { name: "Primeros pasos · 2 de 6" })).toBeTruthy();
    const lista = screen.getByRole("list");
    expect(within(lista).getAllByRole("listitem")).toHaveLength(6);
    expect(screen.getByRole("progressbar", { name: "Primeros pasos hechos" }).getAttribute("aria-valuenow")).toBe("2");
    // Los hechos dicen «Hecho.» y ya no tienen acción; los demás, una sola.
    expect(screen.getAllByText("Hecho.")).toHaveLength(2);
    expect(screen.getByRole("link", { name: /Ver credenciales/ }).getAttribute("href")).toBe("/credenciales");
    expect(screen.queryByRole("link", { name: /Preguntar/ })).toBeNull();
  });

  it("usar la acción lo marca como hecho y «Ocultar» lo quita", () => {
    montar();
    fireEvent.click(screen.getByRole("link", { name: /Jugar: prueba un juego de confianza/ }));
    expect(screen.getByRole("heading", { name: "Primeros pasos · 1 de 6" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Ocultar" }));
    expect(screen.queryByRole("heading", { name: /Primeros pasos/ })).toBeNull();
    cleanup();
    montar();
    expect(screen.queryByRole("heading", { name: /Primeros pasos/ })).toBeNull();
  });

  it("solo sale en la primera semana y mientras falte algún consejo", () => {
    const estado = estadoConsejos(USUARIO, HOY);
    expect(mostrarConsejos(estado, consejosHechos(estado), new Date("2026-12-19T15:00:00Z"))).toBe(true);
    expect(mostrarConsejos(estado, consejosHechos(estado), new Date("2026-12-20T16:00:00Z"))).toBe(false);
    const todos = { ...estado, hechos: ["recordatorio", "instalar", "preguntar_ia", "reel", "credenciales", "confianza"] as const };
    expect(mostrarConsejos({ ...todos, hechos: [...todos.hechos] }, consejosHechos({ ...todos, hechos: [...todos.hechos] }), HOY)).toBe(false);
    expect(consejosHechos(estado, { instalada: true }).has("instalar")).toBe(true);
  });
});

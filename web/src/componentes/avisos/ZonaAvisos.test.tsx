// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { avisar, DURACION_AVISO_MS, limpiarAvisos } from "./avisos";
import { ZonaAvisos } from "./ZonaAvisos";

describe("Avisos breves (Toaster)", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => {
    act(() => limpiarAvisos());
    cleanup();
    vi.useRealTimers();
  });

  it("muestra el aviso en una zona aria-live polite y se cierra solo en unos 4 s", () => {
    render(<ZonaAvisos />);
    const zona = screen.getByRole("region", { name: "Avisos" });
    expect(zona.getAttribute("aria-live")).toBe("polite");
    act(() => {
      avisar("+20 XP", { tono: "logro" });
    });
    expect(screen.getByText("+20 XP")).toBeTruthy();
    act(() => vi.advanceTimersByTime(DURACION_AVISO_MS - 100));
    expect(screen.getByText("+20 XP")).toBeTruthy();
    act(() => vi.advanceTimersByTime(200));
    expect(screen.queryByText("+20 XP")).toBeNull();
  });

  it("se puede cerrar con su botón y no repite el mismo texto", () => {
    render(<ZonaAvisos />);
    act(() => {
      avisar("Guardado");
      avisar("Guardado");
      avisar("Insignia desbloqueada: Escucha activa", { tono: "logro", detalle: "La ves en «Mis insignias»." });
    });
    expect(screen.getAllByText("Guardado")).toHaveLength(1);
    expect(screen.getByText("La ves en «Mis insignias».")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Cerrar aviso: Guardado" }));
    expect(screen.queryByText("Guardado")).toBeNull();
    expect(screen.getByText("Insignia desbloqueada: Escucha activa")).toBeTruthy();
  });
});

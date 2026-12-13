// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PreguntaAdmin } from "../../preguntas/tipos";
import { TarjetaAprobacion } from "./TarjetaAprobacion";

const PREGUNTA: PreguntaAdmin = {
  id: "p-ia-1",
  tipo: "opcion_multiple",
  enunciado: "¿Cuánto dura como máximo la espera en un punto de atención?",
  opciones: ["10 minutos", "20 minutos", "Una hora"],
  habilidad: "protocolos_atencion",
  curso: null,
  correcta: 1,
  explicacion: "Lo dice la circular de ejemplo.",
  fuentes: [{ tipo: "documento", referencia: "Circular de ejemplo, página 2", texto: "La espera no supera 20 minutos." }],
  estado: "borrador",
  origen: "ia",
  grupo: "tecnica",
  documento_id: null,
  cita_verificada: true,
  creada: "2026-12-12T10:00:00Z",
  actualizada: "2026-12-12T10:00:00Z",
  dificultad_b: 0,
};

function montar(cambios: Partial<PreguntaAdmin> = {}, extra: Partial<Parameters<typeof TarjetaAprobacion>[0]> = {}) {
  const manejadores = { alAprobar: vi.fn(), alRechazar: vi.fn(), alEditar: vi.fn() };
  render(<TarjetaAprobacion pregunta={{ ...PREGUNTA, ...cambios }} guardando={null} ocupado={false} {...manejadores} {...extra} />);
  return manejadores;
}

describe("Tarjeta de aprobación", () => {
  afterEach(cleanup);

  it("muestra la pregunta, la correcta en texto y la cita, y llama a cada manejador", () => {
    const m = montar();
    expect(screen.getByRole("article", { name: PREGUNTA.enunciado })).toBeTruthy();
    expect(screen.getByText("Propuesta por la IA")).toBeTruthy();
    expect(screen.getByText("· Correcta").closest("li")?.textContent).toContain("20 minutos");
    expect(screen.getByText(/La espera no supera 20 minutos/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Aprobar" }));
    fireEvent.click(screen.getByRole("button", { name: "Rechazar" }));
    fireEvent.click(screen.getByRole("button", { name: "Editar" }));
    expect(m.alAprobar).toHaveBeenCalledOnce();
    expect(m.alRechazar).toHaveBeenCalledOnce();
    expect(m.alEditar).toHaveBeenCalledWith(expect.any(HTMLButtonElement));
  });

  it("sin cita verificada no deja aprobar y lo explica", () => {
    montar({ cita_verificada: false });
    const aprobar = screen.getByRole("button", { name: "Aprobar" }) as HTMLButtonElement;
    expect(aprobar.disabled).toBe(true);
    expect(screen.getByText("⚠ Sin cita verificada")).toBeTruthy();
    expect(aprobar.getAttribute("aria-describedby")).toBeTruthy();
  });

  it("muestra lo que se está guardando y el error", () => {
    montar({}, { guardando: "descartada", ocupado: true, error: "No se pudo guardar." });
    expect(screen.getByRole("button", { name: "Rechazando…" })).toBeTruthy();
    expect(screen.getByRole("alert").textContent).toBe("No se pudo guardar.");
  });
});

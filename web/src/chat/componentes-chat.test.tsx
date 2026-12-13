// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import respuesta from "../../../contratos/ejemplos/chat_respuesta.json";
import { avisosActuales, limpiarAvisos } from "../componentes/avisos/avisos";
import { AccionesMensaje, valoracionGuardada } from "./AccionesMensaje";
import { PASOS_PENSANDO, Pensando } from "./Pensando";
import { RespuestaConCitas } from "./RespuestaConCitas";

describe("Respuesta con citas", () => {
  afterEach(cleanup);

  it("muestra chips [1] [2] que llevan el foco a la tarjeta de la cita al pie", () => {
    render(<RespuestaConCitas texto={respuesta.texto} citas={respuesta.citas} />);
    const chips = within(screen.getByRole("group", { name: "Fuentes del Manual" })).getAllByRole("button");
    expect(chips.map((c) => c.textContent)).toEqual(["[1]", "[2]"]);
    const tarjetas = within(screen.getByRole("list", { name: "Citas del Manual" })).getAllByRole("listitem");
    expect(tarjetas).toHaveLength(2);
    fireEvent.click(screen.getByRole("button", { name: "Ver la cita 2: capítulo III, página 27" }));
    expect(document.activeElement).toBe(tarjetas[1]);
    expect(tarjetas[1].className).toContain("cita-tarjeta--activa");
    expect(chips[1].getAttribute("aria-controls")).toBe(tarjetas[1].id);
  });

  it("sin citas, solo el texto", () => {
    render(<RespuestaConCitas texto="Sin fuentes." citas={[]} />);
    expect(screen.getByText("Sin fuentes.")).toBeTruthy();
    expect(screen.queryByRole("group", { name: "Fuentes del Manual" })).toBeNull();
  });
});

describe("Estado de pensando", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => {
    cleanup();
    vi.useRealTimers();
  });

  it("avanza por los pasos y el lector oye el actual", () => {
    render(<Pensando cadaMs={1000} />);
    expect(screen.getByRole("status").textContent).toBe(PASOS_PENSANDO[0]);
    act(() => vi.advanceTimersByTime(1000));
    expect(screen.getByRole("status").textContent).toBe(PASOS_PENSANDO[1]);
    act(() => vi.advanceTimersByTime(5000));
    expect(screen.getByRole("status").textContent).toBe(PASOS_PENSANDO[2]);
  });
});

describe("Acciones del mensaje", () => {
  beforeEach(() => localStorage.clear());
  afterEach(() => {
    act(() => limpiarAvisos());
    cleanup();
  });

  it("copia la respuesta", async () => {
    const escribir = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", { value: { writeText: escribir }, configurable: true });
    render(<AccionesMensaje texto="Paso 1." />);
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Copiar" })));
    expect(escribir).toHaveBeenCalledWith("Paso 1.");
    expect(screen.getByRole("button", { name: "Copiado" })).toBeTruthy();
  });

  it("«¿Te sirvió?» guarda la valoración solo en local y avisa «Guardado»", () => {
    render(<AccionesMensaje texto="Paso 2." />);
    const si = screen.getByRole("button", { name: "Sí, me sirvió" });
    fireEvent.click(si);
    expect(si.getAttribute("aria-pressed")).toBe("true");
    expect(valoracionGuardada("Paso 2.")).toBe("util");
    expect(avisosActuales().map((a) => a.texto)).toContain("Guardado");
    expect(localStorage.getItem("confia:chat:valoraciones")).not.toContain("Paso 2.");
    fireEvent.click(screen.getByRole("button", { name: "No me sirvió" }));
    expect(valoracionGuardada("Paso 2.")).toBe("no_util");
    expect(si.getAttribute("aria-pressed")).toBe("false");
  });
});

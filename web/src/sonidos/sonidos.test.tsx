// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi, type MockInstance } from "vitest";
import { ControlSonidos } from "./ControlSonidos";
import {
  CLAVE_SONIDOS,
  guardarSonidos,
  iniciarSonidos,
  reiniciarSonidosParaPruebas,
  reproducir,
  sonidoDeCalificacion,
  sonidosActivados,
  useSonido,
  type NombreSonido,
} from "./sonidos";

let play: MockInstance<HTMLMediaElement["play"]>;
let pause: MockInstance<HTMLMediaElement["pause"]>;

/** Archivos que sonaron, en orden (por el src del <audio>). */
function sonaron(): string[] {
  return play.mock.contexts.map((a) => (a as HTMLAudioElement).src.replace(/^.*\/sonidos\//, "").replace(".mp3", ""));
}

function conGesto() {
  iniciarSonidos();
  fireEvent.pointerDown(document.body);
}

beforeEach(() => {
  reiniciarSonidosParaPruebas();
  localStorage.clear();
  play = vi.spyOn(HTMLMediaElement.prototype, "play").mockResolvedValue(undefined);
  pause = vi.spyOn(HTMLMediaElement.prototype, "pause").mockImplementation(() => undefined);
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  reiniciarSonidosParaPruebas();
});

describe("sonidos", () => {
  it("no suena antes del primer gesto de la persona", () => {
    iniciarSonidos();
    reproducir("acierto");
    expect(play).not.toHaveBeenCalled();

    fireEvent.keyDown(document.body, { key: "Escape" });
    reproducir("acierto");
    expect(play).not.toHaveBeenCalled();

    fireEvent.pointerDown(document.body);
    reproducir("acierto");
    expect(sonaron()).toEqual(["acierto"]);
  });

  it("vienen activados por defecto y la preferencia queda en localStorage", () => {
    expect(sonidosActivados()).toBe(true);
    conGesto();

    guardarSonidos(false);
    expect(localStorage.getItem(CLAVE_SONIDOS)).toBe("no");
    expect(sonidosActivados()).toBe(false);
    reproducir("acierto");
    expect(play).not.toHaveBeenCalled();

    guardarSonidos(true);
    expect(localStorage.getItem(CLAVE_SONIDOS)).toBeNull();
    reproducir("acierto");
    expect(sonaron()).toEqual(["acierto"]);
  });

  it("nunca suena el mismo sonido dos veces a la vez", () => {
    conGesto();
    reproducir("acierto");
    reproducir("acierto");
    reproducir("error");
    expect(sonaron()).toEqual(["acierto", "error"]);

    (play.mock.contexts[0] as HTMLAudioElement).dispatchEvent(new Event("ended"));
    reproducir("acierto");
    expect(sonaron()).toEqual(["acierto", "error", "acierto"]);
  });

  it("si el archivo no carga o el navegador no deja, se ignora en silencio", async () => {
    conGesto();
    play.mockRejectedValueOnce(new DOMException("No permitido", "NotAllowedError"));
    expect(() => reproducir("acierto")).not.toThrow();
    await Promise.resolve();
    await Promise.resolve();
    reproducir("acierto"); // el rechazo liberó el sonido
    expect(play).toHaveBeenCalledTimes(2);

    play.mockImplementationOnce(() => {
      throw new Error("sin audio");
    });
    expect(() => reproducir("error")).not.toThrow();

    const audio = play.mock.contexts[0] as HTMLAudioElement;
    audio.dispatchEvent(new Event("error"));
    audio.dispatchEvent(new Event("ended"));
    reproducir("acierto"); // archivo roto: ya no se intenta
    expect(sonaron().filter((n) => n === "acierto")).toHaveLength(2);
  });

  it("las celebraciones no se pisan: la de mayor prioridad corta a la menor", () => {
    conGesto();
    reproducir("meta_cumplida");
    reproducir("sesion_completada");
    expect(pause).toHaveBeenCalledTimes(1);
    reproducir("xp");
    expect(sonaron()).toEqual(["meta_cumplida", "sesion_completada"]);
  });

  it("los botones principales hacen un toque sutil", () => {
    conGesto();
    const principal = document.createElement("button");
    principal.className = "boton boton-principal";
    const secundario = document.createElement("button");
    secundario.className = "boton boton-secundario";
    document.body.append(principal, secundario);
    fireEvent.click(secundario);
    fireEvent.click(principal);
    expect(sonaron()).toEqual(["toque"]);
    principal.remove();
    secundario.remove();
  });

  it("useSonido suena al montar y con null no suena", () => {
    conGesto();
    function Prueba({ nombre }: { nombre: NombreSonido | null }) {
      useSonido(nombre);
      return null;
    }
    const { rerender } = render(<Prueba nombre={null} />);
    expect(play).not.toHaveBeenCalled();
    rerender(<Prueba nombre="insignia" />);
    expect(sonaron()).toEqual(["insignia"]);
  });

  it("califica la conversación y Tradúcelo: acierto con la mitad o más de criterios bien", () => {
    expect(sonidoDeCalificacion({ aciertos: 2, total: 4 })).toBe("acierto");
    expect(sonidoDeCalificacion({ aciertos: 1, total: 4 })).toBe("error");
    expect(sonidoDeCalificacion({ aciertos: 4, total: 4, intento_manipulacion: true })).toBe("error");
    expect(sonidoDeCalificacion({ aciertos: 0, total: 0 })).toBeNull();
  });
});

describe("ControlSonidos", () => {
  it("muestra Sí marcado por defecto y guarda el cambio", () => {
    render(<ControlSonidos />);
    expect(screen.getByRole("group", { name: "Sonidos" })).toBeTruthy();
    const si = screen.getByRole("radio", { name: "Sí" }) as HTMLInputElement;
    const no = screen.getByRole("radio", { name: "No" }) as HTMLInputElement;
    expect(si.checked).toBe(true);

    fireEvent.click(no);
    expect(no.checked).toBe(true);
    expect(localStorage.getItem(CLAVE_SONIDOS)).toBe("no");

    fireEvent.click(si);
    expect(localStorage.getItem(CLAVE_SONIDOS)).toBeNull();
  });
});

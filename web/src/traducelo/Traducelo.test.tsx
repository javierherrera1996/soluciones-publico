// @vitest-environment jsdom
// /jugar/traducelo contra los manejadores de MSW: la frase, el reloj, la respuesta y el resultado.
import { cleanup, fireEvent, screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";
import frase from "../../../contratos/ejemplos/traducelo_frase.json";
import resultado from "../../../contratos/ejemplos/traducelo_resultado.json";
import { manejadores } from "../../mocks/manejadores";
import { abrirApp } from "../practica/pruebas-utiles";
import { segundosRestantes } from "./Traducelo";

const servidor = setupServer(...manejadores);
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
afterEach(() => {
  cleanup();
  servidor.resetHandlers();
});
afterAll(() => servidor.close());

describe("Tradúcelo claro", () => {
  it("muestra la frase difícil, el reloj de 40 s y el campo", async () => {
    abrirApp("/jugar/traducelo");
    expect(await screen.findByRole("heading", { level: 1, name: frase.titulo })).toBeTruthy();
    expect(screen.getByText(`«${frase.frase_funcionario}»`)).toBeTruthy();
    expect(screen.getByRole("timer").getAttribute("aria-label")).toBe("Quedan 40 segundos");
    expect(screen.getByLabelText("Dilo en lenguaje claro")).toBeTruthy();
  });

  it("envía el texto con los segundos y el momento, y muestra el resultado", async () => {
    let cuerpo: Record<string, unknown> = {};
    servidor.use(
      http.post("*/v1/traducelo/:id/respuesta", async ({ request }) => {
        cuerpo = (await request.json()) as Record<string, unknown>;
        return HttpResponse.json({ ...resultado, momento: "calentamiento" });
      }),
    );
    abrirApp("/jugar/traducelo?momento=calentamiento");
    await screen.findByRole("heading", { level: 1, name: frase.titulo });
    fireEvent.change(screen.getByLabelText("Dilo en lenguaje claro"), { target: { value: "  Recibimos su queja.  " } });
    fireEvent.click(screen.getByRole("button", { name: "Enviar" }));

    expect(await screen.findByRole("heading", { level: 1, name: "Tu resultado" })).toBeTruthy();
    expect(cuerpo.texto).toBe("Recibimos su queja.");
    expect(cuerpo.momento).toBe("calentamiento");
    expect(typeof cuerpo.segundos).toBe("number");
    expect(screen.getByRole("heading", { name: "Una versión clara" })).toBeTruthy();
    expect(screen.getByText(resultado.version_clara)).toBeTruthy();
    const lista = screen.getByRole("list", { name: "Tu resultado por criterio" });
    expect(within(lista).getAllByRole("meter")).toHaveLength(3);
    expect(screen.getByText("Palabras técnicas")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Seguir con mi sesión" })).toBeTruthy();
  });

  it("si llegó fuera de tiempo lo dice", async () => {
    servidor.use(
      http.post("*/v1/traducelo/:id/respuesta", () => HttpResponse.json({ ...resultado, fuera_de_tiempo: true, habilidades: [] })),
    );
    abrirApp("/jugar/traducelo");
    await screen.findByRole("heading", { level: 1, name: frase.titulo });
    fireEvent.change(screen.getByLabelText("Dilo en lenguaje claro"), { target: { value: "Recibimos su queja." } });
    fireEvent.click(screen.getByRole("button", { name: "Enviar" }));
    expect(await screen.findByText(/Llegó después del tiempo/)).toBeTruthy();
  });

  it("los errores de la IA se explican sin tecnicismos", async () => {
    servidor.use(
      http.get("*/v1/traducelo/siguiente", () =>
        HttpResponse.json(
          { error: { codigo: "LIMITE", mensaje: "Hoy ya tradujiste 20 frases, el máximo del día.", reintentable: true } },
          { status: 429 },
        ),
      ),
    );
    abrirApp("/jugar/traducelo");
    const alerta = await screen.findByRole("alert");
    expect(within(alerta).getByRole("heading", { name: "Por hoy llegaste al máximo" })).toBeTruthy();
    expect(alerta.textContent).toContain("20 frases");
  });

  it("cuenta los segundos que quedan", () => {
    expect(segundosRestantes(40, 1_000, 1_000)).toBe(40);
    expect(segundosRestantes(40, 1_000, 31_000)).toBe(10);
    expect(segundosRestantes(40, 0, 45_000)).toBe(-5);
  });
});

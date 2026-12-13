// @vitest-environment jsdom
// /chat contra los manejadores de MSW: ejemplos, burbujas, «escribiendo…», citas del Manual y errores.
import { cleanup, fireEvent, screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";
import respuesta from "../../../contratos/ejemplos/chat_respuesta.json";
import { manejadores } from "../../mocks/manejadores";
import { AVISO, EJEMPLOS } from "../chat/chat";
import { abrirApp } from "../practica/pruebas-utiles";

const servidor = setupServer(...manejadores);
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
afterEach(() => {
  cleanup();
  servidor.resetHandlers();
});
afterAll(() => servidor.close());

describe("Pregúntale a la IA", () => {
  it("muestra el título, los 3 ejemplos y el aviso", async () => {
    abrirApp("/chat");
    expect(await screen.findByRole("heading", { level: 1, name: "Pregúntale a la IA" })).toBeTruthy();
    for (const e of EJEMPLOS) expect(screen.getByRole("button", { name: new RegExp(e.dimension) })).toBeTruthy();
    expect(screen.getByText(AVISO)).toBeTruthy();
    expect(screen.getAllByRole("link", { name: "Pregúntale" }).length).toBeGreaterThan(0);
  });

  it("un ejemplo envía la pregunta y muestra la respuesta con sus citas", async () => {
    abrirApp("/chat");
    fireEvent.click(await screen.findByRole("button", { name: /Técnico/ }));
    expect(screen.getAllByText("Buscando en el Manual…").length).toBeGreaterThan(0);
    const citas = await screen.findByRole("list", { name: "Citas del Manual" });
    expect(within(citas).getAllByRole("listitem")).toHaveLength(respuesta.citas.length);
    expect(screen.getByText(`«${respuesta.citas[0].texto}»`)).toBeTruthy();
    expect(screen.getAllByText("Manual de Servicio a la Ciudadanía, capítulo III, página 31")).toHaveLength(1);
    const conversacion = screen.getByRole("list", { name: "Conversación" });
    expect(within(conversacion).getByText(EJEMPLOS[0].texto)).toBeTruthy();
    expect(screen.queryAllByText("Buscando en el Manual…")).toHaveLength(0);
    expect(screen.queryByRole("heading", { name: "Para empezar, toca un ejemplo" })).toBeNull();
  });

  it("manda el historial y la pregunta nueva", async () => {
    const cuerpos: { mensajes: { rol: string; texto: string }[] }[] = [];
    servidor.use(
      http.post("*/v1/chat", async ({ request }) => {
        cuerpos.push((await request.json()) as (typeof cuerpos)[number]);
        return HttpResponse.json({ texto: `Respuesta ${cuerpos.length}`, citas: [] });
      }),
    );
    abrirApp("/chat");
    const campo = await screen.findByLabelText("Tu pregunta");
    fireEvent.change(campo, { target: { value: "  Llega una persona mayor sin cita  " } });
    fireEvent.click(screen.getByRole("button", { name: "Enviar" }));
    await screen.findByText("Respuesta 1");
    fireEvent.change(campo, { target: { value: "¿Y si está sola?" } });
    fireEvent.keyDown(campo, { key: "Enter" });
    await screen.findByText("Respuesta 2");
    expect(cuerpos[1].mensajes).toEqual([
      { rol: "usuario", texto: "Llega una persona mayor sin cita" },
      { rol: "asistente", texto: "Respuesta 1" },
      { rol: "usuario", texto: "¿Y si está sola?" },
    ]);
    fireEvent.click(screen.getByRole("button", { name: "Nueva conversación" }));
    expect(screen.getByRole("heading", { name: "Para empezar, toca un ejemplo" })).toBeTruthy();
  });

  it("con un dato personal devuelve la pregunta al campo y explica", async () => {
    abrirApp("/chat");
    const campo = (await screen.findByLabelText("Tu pregunta")) as HTMLTextAreaElement;
    fireEvent.change(campo, { target: { value: "Me dio su número 310 555 0101" } });
    fireEvent.click(screen.getByRole("button", { name: "Enviar" }));
    const alerta = await screen.findByRole("alert");
    expect(within(alerta).getByText("Revisa tu mensaje")).toBeTruthy();
    expect(campo.value).toBe("Me dio su número 310 555 0101");
    expect(screen.queryByRole("list", { name: "Conversación" })).toBeNull();
    expect(within(alerta).queryByRole("button", { name: "Intentar de nuevo" })).toBeNull();
  });

  it("si la IA falla deja reintentar", async () => {
    let veces = 0;
    servidor.use(
      http.post("*/v1/chat", () => {
        veces += 1;
        if (veces === 1) {
          return HttpResponse.json(
            { error: { codigo: "LLM_NO_DISPONIBLE", mensaje: "La IA no respondió a tiempo.", reintentable: true } },
            { status: 503 },
          );
        }
        return HttpResponse.json({ texto: "Ahora sí.", citas: [] });
      }),
    );
    abrirApp("/chat");
    fireEvent.click(await screen.findByRole("button", { name: /Estratégico/ }));
    const alerta = await screen.findByRole("alert");
    expect(within(alerta).getByText("La IA tardó demasiado")).toBeTruthy();
    fireEvent.click(within(alerta).getByRole("button", { name: "Intentar de nuevo" }));
    expect(await screen.findByText("Ahora sí.")).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

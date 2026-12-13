// @vitest-environment jsdom
// /jugar/conversacion contra los manejadores de MSW: abrir, conversar, terminar y ver la calificación.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";
import inicio from "../../../contratos/ejemplos/conversacion_inicio.json";
import resultado from "../../../contratos/ejemplos/conversacion_resultado.json";
import { reiniciarJuegosIA } from "../../mocks/juegos_ia";
import { manejadores } from "../../mocks/manejadores";
import { abrirApp } from "../practica/pruebas-utiles";
import { ErrorApi } from "../lib/api";
import { AccionesFinales } from "./Resultado";
import { consulta, explicarError, leerMomento, nivelPuntaje } from "./textos";

const servidor = setupServer(...manejadores);
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
afterEach(() => {
  cleanup();
  servidor.resetHandlers();
  reiniciarJuegosIA();
});
afterAll(() => servidor.close());

const sinIA = (ruta: string, metodo: "get" | "post" = "post") =>
  http[metodo](ruta, () =>
    HttpResponse.json(
      {
        error: {
          codigo: "NO_DISPONIBLE",
          mensaje: "La práctica con IA no está disponible en este momento. Puedes seguir con los otros juegos mientras tanto.",
          reintentable: true,
        },
      },
      { status: 503 },
    ),
  );

async function escribir(texto: string) {
  fireEvent.change(screen.getByLabelText("Tu mensaje"), { target: { value: texto } });
  fireEvent.click(screen.getByRole("button", { name: "Enviar" }));
}

describe("conversación con el ciudadano", () => {
  it("abre con el primer mensaje del ciudadano, el ánimo y el contador de turnos", async () => {
    abrirApp("/jugar/conversacion");
    expect(await screen.findByRole("heading", { level: 1, name: inicio.caso.titulo })).toBeTruthy();
    const chat = screen.getByRole("log", { name: "Conversación" });
    expect(within(chat).getByText(inicio.turnos[0].texto)).toBeTruthy();
    expect(screen.getByText("Ánimo del ciudadano: Molesto")).toBeTruthy();
    expect(screen.getByRole("meter", { name: "Ánimo del ciudadano" }).getAttribute("aria-valuenow")).toBe("30");
    expect(screen.getByText("Turno 1 de 6")).toBeTruthy();
    expect((screen.getByRole("button", { name: "Terminar y ver mi resultado" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("muestra «escribiendo…» mientras responde y luego el mensaje y el ánimo nuevo", async () => {
    abrirApp("/jugar/conversacion");
    await screen.findByRole("heading", { level: 1, name: inicio.caso.titulo });
    await escribir("Entiendo su molestia. Envíeme la factura y hoy le escribo.");
    expect(screen.getByLabelText("El ciudadano está escribiendo")).toBeTruthy();
    expect(await screen.findByText(/Bueno, eso ya es algo/)).toBeTruthy();
    expect(screen.queryByLabelText("El ciudadano está escribiendo")).toBeNull();
    expect(screen.getByText("Ánimo del ciudadano: Inquieto")).toBeTruthy();
    expect(screen.getByText("Turno 2 de 6")).toBeTruthy();
    expect((screen.getByLabelText("Tu mensaje") as HTMLTextAreaElement).value).toBe("");
  });

  it("al terminar muestra cada criterio con barra, «incierto» explicado y la cita del Manual", async () => {
    abrirApp("/jugar/conversacion");
    await screen.findByRole("heading", { level: 1, name: inicio.caso.titulo });
    await escribir("Entiendo su molestia. Envíeme la factura y hoy le escribo.");
    await screen.findByText(/Bueno, eso ya es algo/);
    fireEvent.click(screen.getByRole("button", { name: "Terminar y ver mi resultado" }));

    expect(await screen.findByRole("heading", { level: 1, name: "Tu resultado" })).toBeTruthy();
    const lista = screen.getByRole("list", { name: "Tu resultado por criterio" });
    expect(within(lista).getAllByRole("meter")).toHaveLength(resultado.criterios.length);
    const solucion = within(lista).getByRole("heading", { name: "Solución" }).closest("li") as HTMLElement;
    expect(within(solucion).getByText("Incierto")).toBeTruthy();
    expect(within(solucion).getByText(/no cuenta para tu avance/)).toBeTruthy();
    expect(within(lista).getAllByText(/Manual de Servicio a la Ciudadanía V3/).length).toBeGreaterThan(0);
    expect(screen.getByText("3 de 3 criterios bien")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Otra conversación" })).toBeTruthy();
  });

  it("si vino de la sesión del día, al final vuelve a /sesion?hecho=<momento>", async () => {
    let pedido = "";
    servidor.use(
      http.post("*/v1/conversaciones", ({ request }) => {
        pedido = request.url;
        return HttpResponse.json({ ...inicio, momento: "reto" }, { status: 201 });
      }),
      http.post("*/v1/conversaciones/:id/turnos", () =>
        HttpResponse.json({
          turno_servidor: { n: 1, autor: "servidor", texto: "Hola.", animo: null },
          turno_ciudadano: { n: 2, autor: "ciudadano", texto: "Gracias.", animo: { valor: 95, nivel: "contento" } },
          animo: { valor: 95, nivel: "contento" },
          fin: true,
          turnos_restantes: 5,
        }),
      ),
      http.post("*/v1/conversaciones/:id/calificar", () => HttpResponse.json({ ...resultado, momento: "reto" })),
    );
    abrirApp("/jugar/conversacion?habilidad=empatia&momento=reto");
    await screen.findByRole("heading", { level: 1, name: inicio.caso.titulo });
    expect(new URL(pedido).search).toBe("?habilidad=empatia&momento=reto");
    await escribir("Hola.");
    expect(await screen.findByText(/El ciudadano se despidió/)).toBeTruthy();
    expect(screen.queryByLabelText("Tu mensaje")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Terminar y ver mi resultado" }));
    expect(await screen.findByRole("button", { name: "Seguir con mi sesión" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Otra conversación" })).toBeNull();
  });

  it("«Seguir con mi sesión» lleva a /sesion?hecho=<momento>", async () => {
    function Sesion() {
      return <p>Volviste con {useLocation().search}</p>;
    }
    render(
      <MemoryRouter initialEntries={["/jugar/conversacion"]}>
        <Routes>
          <Route path="/jugar/conversacion" element={<AccionesFinales momento="bonus" alOtra={() => {}} textoOtra="Otra" />} />
          <Route path="/sesion" element={<Sesion />} />
        </Routes>
      </MemoryRouter>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Seguir con mi sesión" }));
    expect(await screen.findByText("Volviste con ?hecho=bonus")).toBeTruthy();
  });

  it("sin la IA explica en palabras sencillas y no ofrece reintentar", async () => {
    servidor.use(sinIA("*/v1/conversaciones"));
    abrirApp("/jugar/conversacion");
    const alerta = await screen.findByRole("alert");
    expect(within(alerta).getByRole("heading", { name: "La práctica con IA no está disponible" })).toBeTruthy();
    expect(within(alerta).queryByRole("button", { name: "Reintentar" })).toBeNull();
    expect(screen.getByRole("button", { name: "Volver al inicio" })).toBeTruthy();
  });

  it("si un turno falla, avisa y no pierde lo escrito", async () => {
    servidor.use(
      http.post("*/v1/conversaciones/:id/turnos", () =>
        HttpResponse.json(
          { error: { codigo: "LLM_NO_DISPONIBLE", mensaje: "La IA está muy ocupada. Intenta de nuevo en un momento.", reintentable: true } },
          { status: 503 },
        ),
      ),
    );
    abrirApp("/jugar/conversacion");
    await screen.findByRole("heading", { level: 1, name: inicio.caso.titulo });
    await escribir("Le ayudo ya mismo.");
    const alerta = await screen.findByRole("alert");
    expect(alerta.textContent).toContain("La IA tardó demasiado");
    expect(alerta.textContent).toContain("Intenta de nuevo en un momento");
    expect((screen.getByLabelText("Tu mensaje") as HTMLTextAreaElement).value).toBe("Le ayudo ya mismo.");
  });

  it("no envía un mensaje vacío", async () => {
    abrirApp("/jugar/conversacion");
    await screen.findByRole("heading", { level: 1, name: inicio.caso.titulo });
    await escribir("   ");
    expect((await screen.findByRole("alert")).textContent).toBe("Escribe tu mensaje antes de enviarlo.");
  });
});

describe("textos de los juegos con IA", () => {
  it("lee el momento y arma la consulta", () => {
    expect(leerMomento("bonus")).toBe("bonus");
    expect(leerMomento("siesta")).toBeNull();
    expect(consulta(null, null)).toBe("");
    expect(consulta("lenguaje_claro", "calentamiento")).toBe("?habilidad=lenguaje_claro&momento=calentamiento");
  });

  it("pone el puntaje en palabras y explica los errores", () => {
    expect([0.75, 0.5, 0.25].map((p) => nivelPuntaje(p).texto)).toEqual(["Bien", "Por mejorar", "Lo que faltó"]);
    const e = explicarError(new ErrorApi("LIMITE", "Hoy ya tuviste 5 conversaciones.", true, 429));
    expect(e).toEqual({ titulo: "Por hoy llegaste al máximo", mensaje: "Hoy ya tuviste 5 conversaciones.", reintentable: true });
    expect(explicarError(new Error("x")).titulo).toBe("Algo salió mal");
  });
});

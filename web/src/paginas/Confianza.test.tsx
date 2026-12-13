// @vitest-environment jsdom
// Juegos de confianza (HAC-28 a HAC-32) contra el servidor falso de mocks/confianza.ts: consentimiento, los cuatro
// juegos, el resultado y la pantalla de resultados.
import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import guardadaPendiente from "../../../contratos/ejemplos/confianza_decision_guardada.json";
import { reiniciarConfianzaFalsa } from "../../mocks/confianza";
import { manejadores } from "../../mocks/manejadores";
import { abrirApp } from "../practica/pruebas-utiles";

const servidor = setupServer(...manejadores);
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
beforeEach(() => reiniciarConfianzaFalsa({ aceptado: true }));
afterEach(() => {
  cleanup();
  servidor.resetHandlers();
});
afterAll(() => servidor.close());

const decisionesEnviadas: unknown[] = [];
function espiarDecisiones() {
  decisionesEnviadas.length = 0;
  servidor.events.on("request:start", async ({ request }) => {
    if (request.method === "POST" && request.url.endsWith("/v1/confianza/decisiones")) {
      decisionesEnviadas.push(await request.clone().json());
    }
  });
}
afterEach(() => servidor.events.removeAllListeners());

async function abrirJuego(nombre: string) {
  abrirApp("/confianza");
  fireEvent.click(await screen.findByRole("button", { name: `Jugar: ${nombre}` }));
  return screen.findByRole("heading", { level: 1, name: nombre });
}

const mas = (accion: string, veces: number) => {
  for (let i = 0; i < veces; i++) fireEvent.click(screen.getByRole("button", { name: accion }));
};

describe("Consentimiento", () => {
  it("sale antes del primer juego, en lenguaje claro, y al aceptar abre los juegos", async () => {
    reiniciarConfianzaFalsa({ aceptado: false });
    abrirApp("/confianza");
    expect(await screen.findByRole("heading", { name: "Antes de jugar: esto es una medición" })).toBeTruthy();
    for (const punto of ["No es una evaluación", "Es voluntario", "Es anónimo", "Estudio a la vista"]) {
      expect(screen.getByText(punto)).toBeTruthy();
    }
    expect(screen.getByText("En esta demo hay jugadores sintéticos")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Ahora no" }).getAttribute("href")).toBe("/inicio");
    fireEvent.click(screen.getByRole("button", { name: "Acepto, quiero jugar" }));
    expect(await screen.findByRole("button", { name: "Jugar: Reparte" })).toBeTruthy();
    expect(screen.getAllByText("Por jugar")).toHaveLength(4);
  });
});

describe("Los cuatro juegos", () => {
  it("Reparte: tocar una ficha la pasa a tu colega y el resultado sale con jugadores sintéticos", async () => {
    espiarDecisiones();
    await abrirJuego("Reparte");
    const reparto = screen.getByRole("group", { name: "Reparto de tus 10 fichas" });
    const fichaMia = reparto.querySelector(".bandeja-mia [data-ficha]")!;
    fireEvent.pointerDown(fichaMia);
    fireEvent.pointerUp(fichaMia);
    expect(within(reparto).getByText("Para tu colega: 1 ficha")).toBeTruthy();
    mas("Una ficha más para tu colega", 4);
    mas("Una ficha menos para tu colega", 1);
    expect(within(reparto).getByText("Para tu colega: 4 fichas")).toBeTruthy();
    expect(reparto.querySelectorAll(".bandeja-otra .ficha")).toHaveLength(4);
    expect(reparto.querySelectorAll(".bandeja-mia .ficha")).toHaveLength(6);

    fireEvent.click(screen.getByRole("button", { name: "Confirmar reparto" }));
    const resultado = await screen.findByRole("article", { name: "Reparte: 9 fichas" });
    expect(within(resultado).getByText("Con jugadores sintéticos")).toBeTruthy();
    expect(within(resultado).getByText("Diste 4 fichas y te quedaste con 6. Tu colega te dio 3 fichas.")).toBeTruthy();
    expect(decisionesEnviadas).toEqual([{ ronda: "base", juego: "dictador", decision: { da: 4 } }]);
    // Sigue el próximo juego.
    fireEvent.click(screen.getByRole("button", { name: "Siguiente: La oferta" }));
    expect(await screen.findByRole("heading", { level: 1, name: "La oferta" })).toBeTruthy();
  });

  it("La oferta: no deja confirmar sin el mínimo y lo muestra con texto, no solo con color", async () => {
    espiarDecisiones();
    await abrirJuego("La oferta");
    mas("Ofrecer una ficha más", 5);
    const confirmar = screen.getByRole("button", { name: "Confirmar" }) as HTMLButtonElement;
    expect(confirmar.disabled).toBe(true);
    const minimo = screen.getByRole("group", { name: "¿Desde cuántas fichas aceptas una oferta?" });
    fireEvent.click(within(minimo).getByRole("radio", { name: "3 fichas" }));
    expect(screen.getByText("Aceptas ofertas de 3 fichas o más. Si te ofrecen menos, nadie gana en esa parte.")).toBeTruthy();
    expect(within(minimo).getAllByText("Sí")).toHaveLength(8);
    expect(within(minimo).getAllByText("No")).toHaveLength(3);
    fireEvent.click(confirmar);
    expect(await screen.findByRole("article", { name: "La oferta: 9 fichas" })).toBeTruthy();
    expect(decisionesEnviadas).toEqual([
      { ronda: "base", juego: "ultimatum", decision: { oferta: 5, minimo_aceptable: 3 } },
    ]);
  });

  it("Confía y triplica: lo enviado crece ×3 y pide decidir los 10 casos", async () => {
    espiarDecisiones();
    await abrirJuego("Confía y triplica");
    mas("Enviar una ficha más", 2);
    expect(screen.getByText("6", { selector: ".triple-numero" })).toBeTruthy();
    expect(document.querySelectorAll(".triple-fichas .ficha")).toHaveLength(6);

    const confirmar = screen.getByRole("button", { name: "Confirmar" }) as HTMLButtonElement;
    expect(confirmar.disabled).toBe(true);
    expect(screen.getByText("Te faltan 10 casos por decidir.")).toBeTruthy();
    fireEvent.change(screen.getByLabelText(/Si te llegan 30/), { target: { value: "10" } });
    expect(screen.getByText("Te faltan 9 casos por decidir.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Completar las que faltan en la misma proporción" }));
    expect(screen.getByText("Listo: decidiste los 10 casos.")).toBeTruthy();
    fireEvent.change(screen.getByLabelText(/Si te llegan 3\b/), { target: { value: "0" } });
    fireEvent.click(confirmar);

    const resultado = await screen.findByRole("article", { name: /^Confía y triplica: \d+ fichas$/ });
    expect(within(resultado).getByText(/Enviaste 2, llegaron 6 y te devolvieron 2\./)).toBeTruthy();
    const [enviada] = decisionesEnviadas as { decision: { envia: number; devuelve: Record<string, number> } }[];
    expect(enviada!.decision.envia).toBe(2);
    expect(enviada!.decision.devuelve).toEqual({
      "3": 0, "6": 2, "9": 3, "12": 4, "15": 5, "18": 6, "21": 7, "24": 8, "27": 9, "30": 10,
    });
  });

  it("Fondo común: la barra se llena hacia la meta de 20 y dice cuánto falta", async () => {
    await abrirJuego("Fondo común");
    mas("Poner una ficha más en el fondo", 6);
    expect(screen.getByRole("img", { name: "Tu aporte llena 6 de 20. Faltan 14 entre los otros 3." })).toBeTruthy();
    expect((document.querySelector(".umbral-tuyo") as HTMLElement).style.width).toBe("30%");
    expect(screen.getByText(/el fondo se duplica a 48 y a cada uno le tocan 12\. Terminarías con 16\./)).toBeTruthy();
    mas("Poner una ficha menos en el fondo", 2);
    expect(screen.getByText(/no llegan a 20 y el fondo se pierde\. Terminarías con 6\./)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Confirmar aporte" }));
    const resultado = await screen.findByRole("article", { name: "Fondo común: 6 fichas" });
    expect(within(resultado).getByText(/no llegaron a 20 y el fondo se perdió/)).toBeTruthy();
  });

  it("fuera de la demo, el resultado llega al día siguiente", async () => {
    servidor.use(http.post("*/v1/confianza/decisiones", () => HttpResponse.json(guardadaPendiente)));
    await abrirJuego("Fondo común");
    fireEvent.click(screen.getByRole("button", { name: "Confirmar aporte" }));
    expect(await screen.findByRole("heading", { name: "¡Decisión guardada!" })).toBeTruthy();
    expect(screen.getByText(/Tu resultado estará listo el/).textContent).toContain("lunes 14 de diciembre");
  });

  it("si la API rechaza la decisión, lo dice y deja intentar de nuevo", async () => {
    servidor.use(
      http.post("*/v1/confianza/decisiones", () =>
        HttpResponse.json(
          { error: { codigo: "VALIDACION", mensaje: "Esa ronda no está abierta ahora.", reintentable: false } },
          { status: 422 },
        ),
      ),
    );
    await abrirJuego("Reparte");
    fireEvent.click(screen.getByRole("button", { name: "Confirmar reparto" }));
    expect((await screen.findByRole("alert")).textContent).toBe("Esa ronda no está abierta ahora.");
    expect((screen.getByRole("button", { name: "Confirmar reparto" }) as HTMLButtonElement).disabled).toBe(false);
  });
});

describe("Resultados", () => {
  it("suma las fichas, dice el bonus de XP y con quién se jugó", async () => {
    await abrirJuego("Reparte");
    mas("Una ficha más para tu colega", 2);
    fireEvent.click(screen.getByRole("button", { name: "Confirmar reparto" }));
    await screen.findByRole("article", { name: "Reparte: 11 fichas" });
    fireEvent.click(screen.getByRole("link", { name: "Ver mis resultados" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Tus resultados" })).toBeTruthy();
    expect(await screen.findByText(/\+11 XP de bonus\./)).toBeTruthy();
    expect(screen.getByText("No cuenta en la liga.")).toBeTruthy();
    const base = screen.getByRole("region", { name: "Línea base" });
    expect(within(base).getByText("Con jugadores sintéticos")).toBeTruthy();
  });

  it("sin juegos todavía, invita a jugar", async () => {
    abrirApp("/confianza/resultados");
    expect(await screen.findByRole("heading", { name: "Todavía no has jugado" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Ir a los juegos" }).getAttribute("href")).toBe("/confianza");
  });

  it("muestra los pendientes con la fecha en que estarán listos", async () => {
    servidor.use(
      http.get("*/v1/confianza/resultados", () =>
        HttpResponse.json({
          resultados: [],
          pendientes: [{ ronda: "base", juego: "dictador", nombre: "Reparte", listo_desde: "2026-12-13" }],
          fichas_totales: 0,
          xp_bonus: 0,
        }),
      ),
    );
    abrirApp("/confianza/resultados");
    expect(await screen.findByRole("heading", { name: "Esperando emparejamiento" })).toBeTruthy();
    expect(screen.getByText(/listo el domingo 13 de diciembre/)).toBeTruthy();
  });
});

describe("Menú", () => {
  it("el usuario llega a los juegos de confianza desde «Practicar»", async () => {
    abrirApp("/jugar");
    const enlace = await screen.findByRole("link", { name: /Juegos de confianza/ });
    expect(enlace.getAttribute("href")).toBe("/confianza");
    await waitFor(() => expect(screen.getAllByRole("link", { name: "Practicar" }).length).toBeGreaterThan(0));
  });
});

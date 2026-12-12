// @vitest-environment jsdom
// Flujo de práctica del sprint 1 (HAC-13) contra los manejadores de MSW: inicio → reto → autoevaluación → logro.
import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";
import caso from "../../../contratos/ejemplos/caso.json";
import estadoJuego from "../../../contratos/ejemplos/estado_juego.json";
import respuestaCreada from "../../../contratos/ejemplos/respuesta_creada.json";
import yo from "../../../contratos/ejemplos/yo.json";
import { manejadores } from "../../mocks/manejadores";
import { abrirApp } from "../practica/pruebas-utiles";

const servidor = setupServer(...manejadores);
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
afterEach(() => {
  cleanup();
  servidor.resetHandlers();
});
afterAll(() => servidor.close());

/** La autoevaluación responde con la racha indicada (el ejemplo trae la misma racha que yo.json: 12). */
function autoevaluacionConRacha(racha: number, alRecibir?: (cuerpo: unknown, id: string) => void) {
  return http.post("*/v1/respuestas/:respuestaId/autoevaluacion", async ({ request, params }) => {
    alRecibir?.(await request.json(), String(params.respuestaId));
    return HttpResponse.json({ ...estadoJuego, racha });
  });
}

async function empezarReto() {
  fireEvent.click(await screen.findByRole("button", { name: "Empezar" }));
  return screen.findByRole("heading", { level: 1, name: caso.titulo });
}

async function responder(texto = "Entiendo su molestia. Le explico ya qué documento falta.") {
  await empezarReto();
  fireEvent.change(screen.getByLabelText("Tu respuesta"), { target: { value: texto } });
  fireEvent.click(screen.getByRole("button", { name: "Enviar" }));
  return screen.findByRole("heading", { level: 1, name: "Califícate" });
}

function elegir(criterio: string, opcion: RegExp) {
  fireEvent.click(within(screen.getByRole("group", { name: criterio })).getByRole("radio", { name: opcion }));
}

async function autoevaluarse() {
  elegir("Empatía", /^Sí/);
  elegir("Claridad", /^A medias/);
  elegir("Solución", /^Sí/);
  elegir("Plazo", /^No/);
  fireEvent.click(screen.getByRole("button", { name: "Guardar" }));
  return screen.findByRole("heading", { level: 1, name: "¡Reto completado!" });
}

const cifraDeRacha = (n: number) => screen.getByText(String(n), { selector: ".cifra-racha-nueva" }).closest(".cifra-racha");

describe("01 · Inicio", () => {
  it("saluda por el nombre de pila y muestra racha, meta diaria y el reto del día", async () => {
    abrirApp();
    expect(await screen.findByRole("heading", { level: 1, name: "Hola, Laura" })).toBeTruthy();
    expect(screen.getByText("Racha 12")).toBeTruthy();
    expect(await screen.findByRole("region", { name: "Racha de 12 días" })).toBeTruthy();
    expect(screen.getByText("70 / 100 XP")).toBeTruthy();
    const reto = screen.getByRole("region", { name: "Reto del día" });
    expect(await within(reto).findByText(caso.titulo)).toBeTruthy();
    expect(within(reto).getByText("Ventanilla")).toBeTruthy();
    expect(within(reto).getByRole("button", { name: "Empezar" })).toBeTruthy();
  });

  it("avisa en español si no puede traer el reto y deja reintentar", async () => {
    servidor.use(
      http.get(
        "*/v1/casos/siguiente",
        () => HttpResponse.json({ error: { codigo: "SIN_PERMISO", mensaje: "Tu rol no permite hacer esto.", reintentable: false } }, { status: 403 }),
        { once: true },
      ),
    );
    abrirApp();
    expect(await screen.findByText("No pudimos traer tu reto")).toBeTruthy();
    expect(screen.getByText("Tu rol no permite hacer esto.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    expect(await screen.findByRole("button", { name: "Empezar" })).toBeTruthy();
  });

  it("si no hay caso siguiente, invita a volver más tarde", async () => {
    servidor.use(
      http.get("*/v1/casos/siguiente", () =>
        HttpResponse.json({ error: { codigo: "NO_ENCONTRADO", mensaje: "No encontramos lo que buscas.", reintentable: false } }, { status: 404 }),
      ),
    );
    abrirApp();
    expect(await screen.findByText(/no hay un reto nuevo para ti/i)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Empezar" })).toBeNull();
  });
});

describe("flujo de práctica", () => {
  it("se completa de inicio a logro y, al volver, refresca juego y caso", async () => {
    let cuerpoRespuesta: unknown;
    let cuerpoAutoevaluacion: unknown;
    let idAutoevaluado = "";
    let racha = 12;
    const pedidos = { juego: 0, caso: 0 };
    servidor.use(
      http.get("*/v1/yo", () => HttpResponse.json({ ...yo, juego: { ...yo.juego, racha } })),
      http.get("*/v1/juego", () => {
        pedidos.juego++;
        return HttpResponse.json({ ...estadoJuego, racha });
      }),
      http.get("*/v1/casos/siguiente", () => {
        pedidos.caso++;
        return HttpResponse.json(caso);
      }),
      http.post("*/v1/respuestas", async ({ request }) => {
        cuerpoRespuesta = await request.json();
        return HttpResponse.json(respuestaCreada, { status: 201 });
      }),
      autoevaluacionConRacha(13, (cuerpo, id) => {
        cuerpoAutoevaluacion = cuerpo;
        idAutoevaluado = id;
        racha = 13;
      }),
    );
    abrirApp();

    // 02 · Reto: canal, ánimo y lo que dice el ciudadano; el foco pasa al título.
    const tituloReto = await empezarReto();
    await waitFor(() => expect(document.activeElement).toBe(tituloReto));
    expect(screen.getByText(caso.enunciado)).toBeTruthy();
    expect(screen.getByText("Ciudadano · en ventanilla")).toBeTruthy();
    expect(screen.getByText("Ánimo: molesto")).toBeTruthy();
    expect(screen.getByRole("progressbar", { name: "Avance del reto" }).getAttribute("aria-valuetext")).toBe("Paso 1 de 3: responde");

    const escrito = "  Entiendo su molestia.\nLe explico ya.  ";
    fireEvent.change(screen.getByLabelText("Tu respuesta"), { target: { value: escrito } });
    expect(screen.getByText(`${escrito.length} / 2000 caracteres`)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Enviar" }));

    // 03a · Autoevaluación: las dos respuestas y la rúbrica con sus anclas.
    const tituloAuto = await screen.findByRole("heading", { level: 1, name: "Califícate" });
    await waitFor(() => expect(document.activeElement).toBe(tituloAuto));
    expect(cuerpoRespuesta).toEqual({ caso_id: caso.id, texto: "Entiendo su molestia.\nLe explico ya." });
    const tuya = screen.getByRole("region", { name: "Tu respuesta" });
    expect(tuya.querySelector(".texto-respuesta")?.textContent).toBe("Entiendo su molestia.\nLe explico ya.");
    expect(within(screen.getByRole("region", { name: "Respuesta modelo" })).getByText(respuestaCreada.respuesta_modelo)).toBeTruthy();
    for (const criterio of respuestaCreada.rubrica.criterios) {
      const grupo = screen.getByRole("group", { name: criterio.nombre });
      expect(within(grupo).getAllByRole("radio")).toHaveLength(3);
      expect(within(grupo).getByRole("radio", { name: new RegExp(`^No 0 ${criterio.anclas["0"]}`) })).toBeTruthy();
      expect(within(grupo).getByRole("radio", { name: new RegExp(`^A medias 0,5 ${criterio.anclas["0.5"]}`) })).toBeTruthy();
      expect(within(grupo).getByRole("radio", { name: new RegExp(`^Sí 1 ${criterio.anclas["1"]}`) })).toBeTruthy();
    }

    // Logro: la racha sube de 12 a 13 y se anima.
    const tituloLogro = await autoevaluarse();
    await waitFor(() => expect(document.activeElement).toBe(tituloLogro));
    expect(idAutoevaluado).toBe(respuestaCreada.respuesta_id);
    expect(cuerpoAutoevaluacion).toEqual({ empatia: 1, claridad: 0.5, solucion: 1, plazo: 0 });
    expect(screen.getByText("¡Tu racha subió a 13 días! Vuelve mañana para seguir sumando.")).toBeTruthy();
    expect(cifraDeRacha(13)?.classList.contains("cifra-racha--sube")).toBe(true);

    // Volver: foco en el saludo y React Query vuelve a pedir juego y caso.
    const antes = { ...pedidos };
    fireEvent.click(screen.getByRole("button", { name: "Volver al inicio" }));
    const saludo = await screen.findByRole("heading", { level: 1, name: "Hola, Laura" });
    await waitFor(() => expect(document.activeElement).toBe(saludo));
    await waitFor(() => {
      expect(pedidos.juego).toBeGreaterThan(antes.juego);
      expect(pedidos.caso).toBeGreaterThan(antes.caso);
    });
    expect(await screen.findByRole("region", { name: "Racha de 13 días" })).toBeTruthy();
    expect(screen.getByText("Racha 13")).toBeTruthy();
  });

  it("no envía una respuesta vacía ni una de más de 2000 caracteres", async () => {
    let envios = 0;
    servidor.use(
      http.post("*/v1/respuestas", () => {
        envios++;
        return HttpResponse.json(respuestaCreada, { status: 201 });
      }),
    );
    abrirApp();
    await empezarReto();
    const campo = screen.getByLabelText("Tu respuesta");
    expect(campo.getAttribute("maxlength")).toBe("2000");

    fireEvent.click(screen.getByRole("button", { name: "Enviar" }));
    expect((await screen.findByRole("alert")).textContent).toBe("Escribe tu respuesta antes de enviarla.");
    expect(campo.getAttribute("aria-invalid")).toBe("true");
    expect(document.activeElement).toBe(campo);

    fireEvent.change(campo, { target: { value: "   \n  " } });
    fireEvent.click(screen.getByRole("button", { name: "Enviar" }));
    expect((await screen.findByRole("alert")).textContent).toBe("Escribe tu respuesta antes de enviarla.");

    fireEvent.change(campo, { target: { value: "a".repeat(2001) } });
    fireEvent.click(screen.getByRole("button", { name: "Enviar" }));
    expect((await screen.findByRole("alert")).textContent).toContain("El máximo es 2000.");

    expect(envios).toBe(0);
    expect(screen.getByRole("heading", { level: 1, name: caso.titulo })).toBeTruthy();
  });

  it("si la API falla al enviar, avisa, conserva la respuesta y deja reintentar", async () => {
    servidor.use(
      http.post(
        "*/v1/respuestas",
        () =>
          HttpResponse.json(
            { error: { codigo: "LLM_NO_DISPONIBLE", mensaje: "El ciudadano no respondió a tiempo. Intenta de nuevo.", reintentable: true } },
            { status: 503 },
          ),
        { once: true },
      ),
    );
    abrirApp();
    await empezarReto();
    const campo = screen.getByLabelText("Tu respuesta") as HTMLTextAreaElement;
    fireEvent.change(campo, { target: { value: "Entiendo su molestia." } });
    fireEvent.click(screen.getByRole("button", { name: "Enviar" }));

    const aviso = await screen.findByRole("alert");
    expect(aviso.textContent).toContain("No pudimos enviar tu respuesta.");
    expect(aviso.textContent).toContain("El ciudadano no respondió a tiempo. Intenta de nuevo.");
    expect(campo.value).toBe("Entiendo su molestia.");

    fireEvent.click(screen.getByRole("button", { name: "Enviar" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Califícate" })).toBeTruthy();
  });

  it("pide marcar los cuatro criterios antes de guardar", async () => {
    let guardados = 0;
    servidor.use(autoevaluacionConRacha(13, () => guardados++));
    abrirApp();
    await responder();
    elegir("Empatía", /^Sí/);
    fireEvent.click(screen.getByRole("button", { name: "Guardar" }));
    expect((await screen.findByRole("alert")).textContent).toBe("Marca una opción en cada criterio. Te falta: Claridad, Solución, Plazo.");
    expect(document.activeElement).toBe(within(screen.getByRole("group", { name: "Claridad" })).getAllByRole("radio")[0]);
    expect(guardados).toBe(0);
  });

  it("si la API falla al guardar, avisa y conserva lo marcado", async () => {
    servidor.use(
      http.post("*/v1/respuestas/:respuestaId/autoevaluacion", () => HttpResponse.json({}, { status: 500 }), { once: true }),
    );
    abrirApp();
    await responder();
    elegir("Empatía", /^Sí/);
    elegir("Claridad", /^A medias/);
    elegir("Solución", /^Sí/);
    elegir("Plazo", /^No/);
    fireEvent.click(screen.getByRole("button", { name: "Guardar" }));
    expect((await screen.findByRole("alert")).textContent).toContain("No pudimos guardar tu autoevaluación.");
    const plazo = within(screen.getByRole("group", { name: "Plazo" })).getByRole("radio", { name: /^No/ }) as HTMLInputElement;
    expect(plazo.checked).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Guardar" }));
    expect(await screen.findByRole("heading", { level: 1, name: "¡Reto completado!" })).toBeTruthy();
  });

  it("solo anima la racha cuando sube", async () => {
    // El ejemplo de estado_juego trae racha 12, igual a la de yo.json: ya había practicado hoy.
    abrirApp();
    await responder();
    await autoevaluarse();
    expect(cifraDeRacha(12)?.classList.contains("cifra-racha--sube")).toBe(false);
    expect(document.querySelector(".cifra-racha-antes")).toBeNull();
    expect(screen.getByText(/hoy ya habías sumado a tu racha/i)).toBeTruthy();
    cleanup();

    servidor.use(autoevaluacionConRacha(13));
    abrirApp();
    await responder();
    await autoevaluarse();
    const cifra = cifraDeRacha(13);
    expect(cifra?.classList.contains("cifra-racha--sube")).toBe(true);
    const vieja = cifra?.querySelector(".cifra-racha-antes");
    expect(vieja?.textContent).toBe("12");
    expect(vieja?.getAttribute("aria-hidden")).toBe("true");
  });

  it("«Salir del reto» vuelve al inicio sin enviar nada", async () => {
    abrirApp();
    await empezarReto();
    fireEvent.click(screen.getByRole("button", { name: "Salir del reto" }));
    const saludo = await screen.findByRole("heading", { level: 1, name: "Hola, Laura" });
    await waitFor(() => expect(document.activeElement).toBe(saludo));
  });
});

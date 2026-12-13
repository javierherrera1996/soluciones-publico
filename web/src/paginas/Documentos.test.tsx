// @vitest-environment jsdom
import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import noDisponible from "../../../contratos/ejemplos/error.no_disponible.json";
import perfilDemo from "../../../contratos/ejemplos/perfil.demo.json";
import { manejadoresDocumentos, PREGUNTAS_POR_LLAMADA, reiniciarDocumentos } from "../../mocks/documentos";
import { BASE, montar } from "../admin/pruebas";
import { MENSAJE_DEMO, MENSAJE_IA_NO_DISPONIBLE, RUTA_BORRADORES_IA } from "../documentos/consultas";
import type { Documento } from "../documentos/tipos";
import type { Perfil } from "../lib/tipos";
import { Documentos } from "./Documentos";

const servidor = setupServer(...manejadoresDocumentos);
const pedidos: Array<{ metodo: string; ruta: string }> = [];
servidor.events.on("request:start", ({ request }) => {
  pedidos.push({ metodo: request.method, ruta: new URL(request.url).pathname });
});
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
beforeEach(() => {
  reiniciarDocumentos();
  pedidos.length = 0;
});
afterEach(() => {
  servidor.resetHandlers();
  cleanup();
});
afterAll(() => servidor.close());

const TURNOS = "Protocolo de turnos (documento de ejemplo)";
const CIRCULAR = "Circular de horarios de atención (documento de ejemplo)";
const TEXTO = "Los puntos de atención abren de lunes a viernes de 7:00 a. m. a 4:30 p. m. en jornada continua.";

/** La tarjeta de un documento, por su título. */
function tarjeta(titulo: string) {
  return within(screen.getByRole("heading", { level: 3, name: titulo }).closest("li") as HTMLElement);
}

async function abrir(perfil?: Perfil) {
  montar(<Documentos />, { perfil, ruta: "/documentos" });
  await screen.findByRole("heading", { level: 3, name: CIRCULAR });
}

/** La tarjeta del formulario «Subir un documento». */
function formulario() {
  return within(screen.getByRole("region", { name: "Subir un documento" }));
}

function escribir(etiqueta: string, valor: string) {
  fireEvent.change(screen.getByLabelText(etiqueta), { target: { value: valor } });
}

function diferido() {
  let soltar!: () => void;
  const promesa = new Promise<void>((resolver) => (soltar = resolver));
  return { promesa, soltar };
}

describe("A4 · Documentos", () => {
  it("muestra el aviso de datos personales y la lista con estado y preguntas generadas", async () => {
    montar(<Documentos />, { ruta: "/documentos" });
    expect(screen.getByText("Cargando documentos…")).toBeTruthy();
    await screen.findByRole("heading", { level: 3, name: CIRCULAR });

    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Documentos");
    expect(screen.getByText("No subas documentos con datos personales.")).toBeTruthy();

    const titulos = screen.getAllByRole("heading", { level: 3 }).map((h) => h.textContent);
    expect(titulos).toEqual([TURNOS, CIRCULAR]);

    const turnos = tarjeta(TURNOS);
    expect(turnos.getByText("Error")).toBeTruthy();
    expect(turnos.getByText(/0 preguntas generadas/)).toBeTruthy();
    expect(turnos.getByRole("alert").textContent).toBe("La IA no respondió a tiempo. Intenta generar de nuevo.");
    expect(turnos.queryByRole("link")).toBeNull();

    const circular = tarjeta(CIRCULAR);
    expect(circular.getByText("Listo")).toBeTruthy();
    expect(circular.getByText(/1 pregunta generada/)).toBeTruthy();
    expect(circular.getByRole("link", { name: "Revisar las preguntas en borrador" }).getAttribute("href")).toBe(
      RUTA_BORRADORES_IA,
    );
    expect(circular.getByRole("button", { name: "Generar preguntas" })).toBeTruthy();
  });

  it("sin documentos, lo dice", async () => {
    servidor.use(http.get(`${BASE}/v1/admin/documentos`, () => HttpResponse.json({ documentos: [] })));
    montar(<Documentos />, { ruta: "/documentos" });
    expect(await screen.findByText("Todavía no hay documentos")).toBeTruthy();
  });

  it("si la lista no carga, muestra el error y deja reintentar", async () => {
    servidor.use(http.get(`${BASE}/v1/admin/documentos`, () => new HttpResponse(null, { status: 500 }), { once: true }));
    servidor.use(http.get(`${BASE}/v1/admin/documentos`, () => new HttpResponse(null, { status: 500 }), { once: true }));
    servidor.use(http.get(`${BASE}/v1/admin/documentos`, () => new HttpResponse(null, { status: 500 }), { once: true }));
    montar(<Documentos />, { ruta: "/documentos" });
    expect(await screen.findByText("No pudimos cargar los documentos")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    expect(await screen.findByRole("heading", { level: 3, name: CIRCULAR })).toBeTruthy();
  });

  it("sube un texto pegado y lo pone primero en la lista", async () => {
    await abrir();
    escribir("Título", "  Manual de ventanilla (ejemplo) ");
    escribir("Texto", TEXTO);
    expect(screen.getByText(`${TEXTO.length} de 200.000 caracteres`)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Subir documento" }));

    expect(await screen.findByText(/Subiste «Manual de ventanilla \(ejemplo\)»/)).toBeTruthy();
    await waitFor(() =>
      expect(screen.getAllByRole("heading", { level: 3 }).map((h) => h.textContent)[0]).toBe("Manual de ventanilla (ejemplo)"),
    );
    expect(tarjeta("Manual de ventanilla (ejemplo)").getByText(/0 preguntas generadas/)).toBeTruthy();
    expect((screen.getByLabelText("Título") as HTMLInputElement).value).toBe("");
    expect((screen.getByLabelText("Texto") as HTMLTextAreaElement).value).toBe("");
  });

  it("pide título y texto antes de subir, sin llamar a la API", async () => {
    await abrir();
    fireEvent.click(screen.getByRole("button", { name: "Subir documento" }));
    expect(formulario().getByRole("alert").textContent).toBe("Escribe un título para el documento.");
    escribir("Título", "Un título");
    fireEvent.click(screen.getByRole("button", { name: "Subir documento" }));
    expect(formulario().getByRole("alert").textContent).toMatch(/Pega el texto del documento/);
    expect(pedidos.filter((p) => p.metodo === "POST")).toEqual([]);
  });

  it("muestra el rechazo de la API si el texto trae datos personales y no borra lo escrito", async () => {
    await abrir();
    escribir("Título", "Caso de una ciudadana");
    escribir("Texto", `${TEXTO} Escribió desde laura.gomez@ejemplo.test.`);
    fireEvent.click(screen.getByRole("button", { name: "Subir documento" }));

    const alerta = await formulario().findByRole("alert");
    expect(alerta.textContent).toMatch(/trae un correo/);
    expect(alerta.textContent).toMatch(/No subas documentos con datos personales/);
    expect((screen.getByLabelText("Texto") as HTMLTextAreaElement).value).toMatch(/laura\.gomez/);
    expect(screen.getAllByRole("heading", { level: 3 })).toHaveLength(2);
  });

  it("lee un .md en el navegador y sugiere el título por el nombre del archivo", async () => {
    await abrir();
    const archivo = new File([`﻿# Protocolo\r\n\r\n${TEXTO}`], "protocolo_de-ventanilla.md", { type: "text/markdown" });
    fireEvent.change(screen.getByLabelText("Archivo .txt o .md"), { target: { files: [archivo] } });

    await waitFor(() => expect((screen.getByLabelText("Texto") as HTMLTextAreaElement).value).toBe(`# Protocolo\n\n${TEXTO}`));
    expect((screen.getByLabelText("Título") as HTMLInputElement).value).toBe("protocolo de ventanilla");
    expect(screen.getByText(/leído de protocolo_de-ventanilla\.md/)).toBeTruthy();
    expect(pedidos.filter((p) => p.metodo === "POST")).toEqual([]); // el archivo no se sube solo
  });

  it("no lee un PDF y dice qué hacer", async () => {
    await abrir();
    const archivo = new File(["%PDF-1.7"], "manual.pdf", { type: "application/pdf" });
    fireEvent.change(screen.getByLabelText("Archivo .txt o .md"), { target: { files: [archivo] } });
    expect((await formulario().findByRole("alert")).textContent).toMatch(/Solo se pueden leer archivos \.txt o \.md/);
    expect((screen.getByLabelText("Texto") as HTMLTextAreaElement).value).toBe("");
  });

  it("genera preguntas: espera con aviso y botón apagado, y al terminar enlaza a los borradores", async () => {
    const espera = diferido();
    servidor.use(
      http.post(`${BASE}/v1/admin/documentos/:id/generar`, async ({ params }) => {
        await espera.promesa;
        const listo: Documento = {
          id: String(params.id),
          titulo: TURNOS,
          estado: "listo",
          creado: "2026-12-12T16:05:00-05:00",
          preguntas_generadas: 5,
          error: null,
        };
        return HttpResponse.json(listo);
      }),
    );
    await abrir();
    fireEvent.click(tarjeta(TURNOS).getByRole("button", { name: "Generar preguntas" }));

    const boton = await tarjeta(TURNOS).findByRole("button", { name: "Generando preguntas…" });
    expect((boton as HTMLButtonElement).disabled).toBe(true);
    expect(tarjeta(TURNOS).getByText(/Tarda unos 30 segundos/)).toBeTruthy();
    expect(tarjeta(TURNOS).getByText("Procesando")).toBeTruthy();
    expect(tarjeta(TURNOS).queryByRole("alert")).toBeNull(); // el error viejo no se ve mientras genera

    espera.soltar();
    expect(await tarjeta(TURNOS).findByText(/La IA propuso 5 preguntas nuevas/)).toBeTruthy();
    expect(tarjeta(TURNOS).getByText("Listo")).toBeTruthy();
    expect(tarjeta(TURNOS).getByText(/5 preguntas generadas/)).toBeTruthy();
    expect(tarjeta(TURNOS).getByRole("link", { name: "Revisar las preguntas en borrador" }).getAttribute("href")).toBe(
      "/preguntas?estado=borrador&origen=ia",
    );
    expect(tarjeta(TURNOS).getByRole("button", { name: "Generar preguntas" })).toBeTruthy();
  });

  it("con el servidor falso, cada generación suma preguntas", async () => {
    await abrir();
    fireEvent.click(tarjeta(CIRCULAR).getByRole("button", { name: "Generar preguntas" }));
    expect(await tarjeta(CIRCULAR).findByText(`¡Listo! La IA propuso ${PREGUNTAS_POR_LLAMADA} preguntas nuevas. Quedan en borrador hasta que alguien las revise.`)).toBeTruthy();
    expect(tarjeta(CIRCULAR).getByText(/6 preguntas generadas/)).toBeTruthy();
  });

  it("si la IA falla, muestra el mensaje del documento en error", async () => {
    servidor.use(
      http.post(`${BASE}/v1/admin/documentos/:id/generar`, ({ params }) =>
        HttpResponse.json({
          id: String(params.id),
          titulo: CIRCULAR,
          estado: "error",
          creado: "2026-12-12T15:30:00-05:00",
          preguntas_generadas: 1,
          error: "La IA no quiso sacar preguntas de este documento.",
        } satisfies Documento),
      ),
    );
    await abrir();
    fireEvent.click(tarjeta(CIRCULAR).getByRole("button", { name: "Generar preguntas" }));
    expect((await tarjeta(CIRCULAR).findByRole("alert")).textContent).toBe("La IA no quiso sacar preguntas de este documento.");
    expect(tarjeta(CIRCULAR).getByText("Error")).toBeTruthy();
    expect(tarjeta(CIRCULAR).queryByText(/La IA propuso/)).toBeNull();
  });

  it("con NO_DISPONIBLE dice que la IA no está disponible y vuelve a pedir la lista", async () => {
    servidor.use(http.post(`${BASE}/v1/admin/documentos/:id/generar`, () => HttpResponse.json(noDisponible, { status: 503 })));
    await abrir();
    fireEvent.click(tarjeta(CIRCULAR).getByRole("button", { name: "Generar preguntas" }));
    expect((await tarjeta(CIRCULAR).findByRole("alert")).textContent).toBe(MENSAJE_IA_NO_DISPONIBLE);
    await waitFor(() => expect(tarjeta(CIRCULAR).getByText("Listo")).toBeTruthy());
    expect(pedidos.filter((p) => p.metodo === "POST")).toHaveLength(1); // no se reintenta sola
  });

  it("la cuenta demo ve todo pero no puede subir ni generar", async () => {
    await abrir(perfilDemo as Perfil);
    expect(screen.getAllByText(MENSAJE_DEMO).length).toBeGreaterThan(0);
    // Quedan apagados por el <fieldset disabled>.
    expect(screen.getByLabelText("Título").matches(":disabled")).toBe(true);
    expect(screen.getByLabelText("Texto").matches(":disabled")).toBe(true);
    expect(screen.getByRole("button", { name: "Subir documento" }).matches(":disabled")).toBe(true);
    expect(screen.getByRole("button", { name: "Elegir un archivo .txt o .md" }).matches(":disabled")).toBe(true);
    for (const boton of screen.getAllByRole("button", { name: "Generar preguntas" })) {
      expect((boton as HTMLButtonElement).disabled).toBe(true);
      fireEvent.click(boton);
    }
    fireEvent.submit(screen.getByRole("button", { name: "Subir documento" }).closest("form") as HTMLFormElement);
    expect(pedidos.filter((p) => p.metodo === "POST")).toEqual([]);
  });
});

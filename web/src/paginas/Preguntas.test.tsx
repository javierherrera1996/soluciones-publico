// @vitest-environment jsdom
import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import perfilDemo from "../../../contratos/ejemplos/perfil.demo.json";
import { bancoFalso, IMAGEN_SEMILLA as imagen, manejadoresPreguntas, SIN_CITA } from "../../mocks/preguntas";
import { BASE, cuerpoError, montar } from "../admin/pruebas";
import type { Perfil } from "../lib/tipos";
import { MENSAJE_DEMO } from "../preguntas/consultas";
import { Preguntas } from "./Preguntas";

const servidor = setupServer(...manejadoresPreguntas);
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
beforeEach(() => bancoFalso.reiniciar());
afterEach(() => {
  servidor.resetHandlers();
  cleanup();
});
afterAll(() => servidor.close());

const ENUNCIADO_IA = "Según la circular, los puntos de atención abren los sábados en la mañana.";
const ENUNCIADO_SIN_CITA = "Según la circular de ejemplo, ¿cuánto dura como máximo la espera en un punto de atención?";
const ENUNCIADO_SEMILLA = "Un ciudadano le grita porque su trámite se demoró. ¿Qué le dice primero?";
const ENUNCIADO_MANUAL = "Un ciudadano llega angustiado porque no entiende una respuesta. ¿Qué hace primero?";

/** La tarjeta (o grupo de filas) de una pregunta. */
function item(enunciado: string): HTMLElement {
  return screen.getByText(enunciado, { selector: "strong" }).closest("tbody") as HTMLElement;
}

const enunciados = () => screen.queryAllByText(/.+/, { selector: "strong.preguntas-enunciado" }).map((e) => e.textContent);

async function abrir(perfil?: Perfil) {
  montar(<Preguntas />, { perfil, ruta: "/preguntas" });
  await screen.findByText(ENUNCIADO_SEMILLA, { selector: "strong" });
}

async function verDetalle(enunciado: string) {
  fireEvent.click(within(item(enunciado)).getByRole("button", { name: /Ver detalle/ }));
  return within(item(enunciado));
}

describe("A4 · Banco de preguntas", () => {
  it("carga la lista con el conteo, los estados, el origen y «sin cita»", async () => {
    montar(<Preguntas />, { ruta: "/preguntas" });
    expect(screen.getByText("Cargando el banco…")).toBeTruthy();
    await screen.findByText(ENUNCIADO_SEMILLA, { selector: "strong" });

    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Banco de preguntas");
    expect(screen.getByRole("tab", { name: "Todas · 5" }).getAttribute("aria-selected")).toBe("true");
    expect(screen.getByRole("tab", { name: "Borradores · 2" })).toBeTruthy();
    expect(screen.getByRole("tab", { name: "Aprobadas · 2" })).toBeTruthy();
    expect(screen.getByRole("tab", { name: "Descartadas · 1" })).toBeTruthy();
    expect(enunciados()).toEqual([
      ENUNCIADO_IA,
      ENUNCIADO_SIN_CITA,
      ENUNCIADO_SEMILLA,
      ENUNCIADO_MANUAL,
      "Una respuesta clara usa siglas sin explicarlas, para ser breve.",
    ]);

    const ia = within(item(ENUNCIADO_IA));
    expect(ia.getByText("Borrador")).toBeTruthy();
    expect(ia.getByText("IA")).toBeTruthy();
    expect(ia.getByText("Gestión de peticiones")).toBeTruthy();
    expect(ia.getByText("Verdadero o falso")).toBeTruthy();
    expect(ia.queryByText("Sin cita")).toBeNull();
    expect(within(item(ENUNCIADO_SIN_CITA)).getByText("Sin cita")).toBeTruthy();
    const semilla = within(item(ENUNCIADO_SEMILLA));
    expect(semilla.getByText("Aprobada")).toBeTruthy();
    expect(semilla.getByText("Semilla")).toBeTruthy();
    expect(semilla.getByText("curso-alterado")).toBeTruthy();
    expect(within(item(ENUNCIADO_MANUAL)).getByText("Manual")).toBeTruthy();
  });

  it("filtra por estado, origen y búsqueda; el conteo no cambia", async () => {
    await abrir();
    fireEvent.click(screen.getByRole("tab", { name: "Borradores · 2" }));
    await waitFor(() => expect(enunciados()).toEqual([ENUNCIADO_IA, ENUNCIADO_SIN_CITA]));
    expect(bancoFalso.pedidos.at(-1)?.searchParams.get("estado")).toBe("borrador");

    fireEvent.change(screen.getByLabelText("Origen"), { target: { value: "manual" } });
    await waitFor(() => expect(screen.getByText("No hay preguntas con estos filtros")).toBeTruthy());
    fireEvent.click(screen.getByRole("button", { name: "Ver todas las preguntas" }));
    await waitFor(() => expect(enunciados()).toHaveLength(5));

    fireEvent.change(screen.getByLabelText("Buscar"), { target: { value: "siglas" } });
    await waitFor(() => expect(enunciados()).toEqual(["Una respuesta clara usa siglas sin explicarlas, para ser breve."]));
    expect(bancoFalso.pedidos.at(-1)?.searchParams.get("q")).toBe("siglas");
    expect(screen.getByRole("tab", { name: "Todas · 5" })).toBeTruthy();

    fireEvent.change(screen.getByLabelText("Buscar"), { target: { value: "nada de esto" } });
    await screen.findByText("Ninguna pregunta coincide con la búsqueda");
  });

  it("abre con los filtros de la URL, como el enlace de Documentos a los borradores de la IA", async () => {
    montar(<Preguntas />, { ruta: "/preguntas?estado=borrador&origen=ia&q=circular" });
    await waitFor(() => expect(enunciados()).toEqual([ENUNCIADO_IA, ENUNCIADO_SIN_CITA]));
    const pedido = bancoFalso.pedidos.at(-1);
    expect([pedido?.searchParams.get("estado"), pedido?.searchParams.get("origen"), pedido?.searchParams.get("q")]).toEqual(["borrador", "ia", "circular"]);
    expect(screen.getByRole("tab", { name: "Borradores · 2" }).getAttribute("aria-selected")).toBe("true");
    expect((screen.getByLabelText("Origen") as HTMLSelectElement).value).toBe("ia");
    expect((screen.getByLabelText("Buscar") as HTMLInputElement).value).toBe("circular");
  });

  it("ignora filtros desconocidos en la URL", async () => {
    montar(<Preguntas />, { ruta: "/preguntas?estado=publicada&origen=toString" });
    await screen.findByText(ENUNCIADO_SEMILLA, { selector: "strong" });
    expect(bancoFalso.pedidos[0].search).toBe("");
  });

  it("el detalle muestra la imagen, las opciones con la correcta, la explicación y las fuentes", async () => {
    await abrir();
    const detalle = await verDetalle(ENUNCIADO_SEMILLA);
    expect(detalle.getByRole("button", { name: /Ocultar detalle/ }).getAttribute("aria-expanded")).toBe("true");

    const figura = detalle.getByRole("img");
    expect(figura.getAttribute("alt")).toBe(imagen.alt);
    expect(figura.getAttribute("src")).toBe(imagen.url);
    expect(detalle.getByText(imagen.credito)).toBeTruthy();

    const opciones = detalle.getAllByRole("listitem").filter((li) => li.classList.contains("preguntas-opcion"));
    expect(opciones).toHaveLength(4);
    expect(within(opciones[1]).getByText("Correcta")).toBeTruthy();
    expect(opciones.filter((o) => within(o).queryByText("Correcta"))).toHaveLength(1);
    expect(detalle.getByRole("heading", { name: "Explicación" })).toBeTruthy();
    expect(detalle.getAllByText("Manual de Servicio").length).toBeGreaterThan(0);
    expect(detalle.getAllByText(/Manual V3, capítulo III, página 60/).length).toBeGreaterThan(0);
    // Ya está aprobada: se puede descartar o editar.
    expect(detalle.queryByRole("button", { name: "Aprobar" })).toBeNull();
    expect(detalle.getByRole("button", { name: "Descartar" })).toBeTruthy();
    expect(detalle.getByRole("button", { name: "Editar" })).toBeTruthy();
  });

  it("aprueba un borrador con la cita verificada", async () => {
    await abrir();
    const detalle = await verDetalle(ENUNCIADO_IA);
    fireEvent.click(detalle.getByRole("button", { name: "Aprobar" }));
    await screen.findByText(/¡Listo! La pregunta quedó aprobada/);
    expect(bancoFalso.cambios).toEqual([{ id: "ia-7c1e9a2b", cuerpo: { estado: "aprobada" } }]);
    await screen.findByRole("tab", { name: "Aprobadas · 3" });
    expect(within(item(ENUNCIADO_IA)).getByText("Aprobada")).toBeTruthy();
  });

  it("una pregunta sin cita no se puede aprobar, pero sí descartar", async () => {
    await abrir();
    const detalle = await verDetalle(ENUNCIADO_SIN_CITA);
    const aprobar = detalle.getByRole("button", { name: "Aprobar" }) as HTMLButtonElement;
    expect(aprobar.disabled).toBe(true);
    const explicacion = document.getElementById(aprobar.getAttribute("aria-describedby") ?? "");
    expect(explicacion?.textContent).toMatch(/no se puede aprobar/);
    expect(detalle.getByText(/Dato de ejemplo: esta cita no está en el documento/)).toBeTruthy();

    fireEvent.click(detalle.getByRole("button", { name: "Descartar" }));
    await screen.findByText("Listo. La pregunta quedó descartada.");
    await screen.findByRole("tab", { name: "Descartadas · 2" });
  });

  it("muestra el error de la API al decidir", async () => {
    servidor.use(http.patch(`${BASE}/v1/admin/preguntas/:id`, () => HttpResponse.json(cuerpoError("VALIDACION", SIN_CITA), { status: 422 })));
    await abrir();
    const detalle = await verDetalle(ENUNCIADO_IA);
    fireEvent.click(detalle.getByRole("button", { name: "Aprobar" }));
    expect((await detalle.findByRole("alert")).textContent).toBe(SIN_CITA);
  });

  it("con la cuenta demo, todo se ve y nada se puede cambiar", async () => {
    await abrir(perfilDemo as Perfil);
    expect(screen.getByText(MENSAJE_DEMO)).toBeTruthy();
    const nueva = screen.getByRole("button", { name: /Nueva pregunta/ }) as HTMLButtonElement;
    expect(nueva.disabled).toBe(true);
    expect(nueva.getAttribute("aria-describedby")).toBe("preguntas-nota-demo");

    const detalle = await verDetalle(ENUNCIADO_IA);
    for (const nombre of ["Aprobar", "Descartar", "Editar"]) {
      const boton = detalle.getByRole("button", { name: nombre }) as HTMLButtonElement;
      expect(boton.disabled).toBe(true);
      expect(boton.getAttribute("aria-describedby")).toContain("preguntas-nota-demo");
    }
    expect(detalle.getByText("Con la cuenta demo, las acciones están apagadas.")).toBeTruthy();
    expect(bancoFalso.cambios).toEqual([]);
  });

  it("edita una pregunta: manda solo lo que cambió", async () => {
    await abrir();
    const detalle = await verDetalle(ENUNCIADO_MANUAL);
    fireEvent.click(detalle.getByRole("button", { name: "Editar" }));
    const dialogo = within(await screen.findByRole("dialog", { name: "Editar pregunta" }));
    expect((dialogo.getByLabelText("Pregunta") as HTMLTextAreaElement).value).toBe(ENUNCIADO_MANUAL);
    expect((dialogo.getByLabelText("La correcta es la B") as HTMLInputElement).checked).toBe(true);

    fireEvent.click(dialogo.getByRole("button", { name: "Guardar cambios" }));
    expect(dialogo.getByText("No cambiaste nada todavía.")).toBeTruthy();
    expect(bancoFalso.cambios).toEqual([]);

    fireEvent.change(dialogo.getByLabelText("Pregunta"), { target: { value: "Una ciudadana no entiende una respuesta. ¿Qué hace primero?" } });
    fireEvent.click(dialogo.getByLabelText("La correcta es la C"));
    fireEvent.click(dialogo.getByRole("button", { name: "Guardar cambios" }));
    await screen.findByText("¡Listo! Guardamos los cambios.");
    expect(bancoFalso.cambios).toEqual([
      { id: "manual-ejemplo-1", cuerpo: { enunciado: "Una ciudadana no entiende una respuesta. ¿Qué hace primero?", correcta: 2 } },
    ]);
    expect(screen.queryByRole("dialog")).toBeNull();
    await screen.findByText("Una ciudadana no entiende una respuesta. ¿Qué hace primero?", { selector: "strong" });
  });

  it("crea una pregunta a mano después de revisar los campos", async () => {
    await abrir();
    fireEvent.click(screen.getByRole("button", { name: /Nueva pregunta/ }));
    const dialogo = within(await screen.findByRole("dialog", { name: "Nueva pregunta" }));

    fireEvent.click(dialogo.getByRole("button", { name: "Crear pregunta" }));
    expect(dialogo.getByText("Escribe la pregunta.")).toBeTruthy();
    expect(document.activeElement).toBe(dialogo.getByLabelText("Pregunta"));
    expect(bancoFalso.creadas).toEqual([]);

    fireEvent.change(dialogo.getByLabelText("Pregunta"), { target: { value: "¿Qué hace si no sabe la respuesta?" } });
    ["Inventa una respuesta.", "Dice que averigua y vuelve.", "Cuelga.", "Lo manda a otra oficina."].forEach((texto, i) => {
      fireEvent.change(dialogo.getByLabelText(`Opción ${"ABCD"[i]}`), { target: { value: texto } });
    });
    fireEvent.click(dialogo.getByLabelText("La correcta es la B"));
    fireEvent.change(dialogo.getByLabelText("Explicación"), { target: { value: "Averiguar y volver es honesto." } });
    fireEvent.change(dialogo.getByLabelText("Tipo", { selector: "select" }), { target: { value: "otra" } });
    fireEvent.change(dialogo.getByLabelText("De dónde sale"), { target: { value: "Guía del equipo (dato de ejemplo)" } });
    fireEvent.change(dialogo.getByLabelText("Habilidad"), { target: { value: "empatia" } });
    fireEvent.click(dialogo.getByLabelText("Borrador: la reviso después"));
    fireEvent.click(dialogo.getByRole("button", { name: "Crear pregunta" }));

    await screen.findByText(/La pregunta quedó como borrador/);
    expect(bancoFalso.creadas).toEqual([
      {
        tipo: "opcion_multiple",
        enunciado: "¿Qué hace si no sabe la respuesta?",
        opciones: ["Inventa una respuesta.", "Dice que averigua y vuelve.", "Cuelga.", "Lo manda a otra oficina."],
        correcta: 1,
        explicacion: "Averiguar y volver es honesto.",
        fuentes: [{ tipo: "otra", referencia: "Guía del equipo (dato de ejemplo)" }],
        grupo: "socioemocional",
        habilidad: "empatia",
        curso: null,
        estado: "borrador",
      },
    ]);
    await screen.findByRole("tab", { name: "Todas · 6" });
  });

  it("si la cita no está en el documento, el diálogo dice por qué no se puede crear aprobada", async () => {
    await abrir();
    fireEvent.click(screen.getByRole("button", { name: /Nueva pregunta/ }));
    const dialogo = within(await screen.findByRole("dialog", { name: "Nueva pregunta" }));
    fireEvent.click(dialogo.getByLabelText("Verdadero o falso"));
    fireEvent.change(dialogo.getByLabelText("Pregunta"), { target: { value: "La espera nunca pasa de 30 minutos." } });
    fireEvent.change(dialogo.getByLabelText("Explicación"), { target: { value: "La circular no lo dice." } });
    fireEvent.change(dialogo.getByLabelText("Tipo", { selector: "select" }), { target: { value: "documento" } });
    fireEvent.change(dialogo.getByLabelText("De dónde sale"), { target: { value: "Circular de ejemplo" } });
    fireEvent.change(dialogo.getByLabelText("Cita tal cual"), { target: { value: "La espera nunca pasa de 30 minutos." } });
    fireEvent.change(dialogo.getByLabelText("Id del documento"), { target: { value: "4d5e6f70-8192-4a3b-9c4d-5e6f7a8b9c0d" } });
    fireEvent.change(dialogo.getByLabelText("Habilidad"), { target: { value: "protocolos_atencion" } });
    fireEvent.click(dialogo.getByRole("button", { name: "Crear pregunta" }));

    expect((await dialogo.findByRole("alert")).textContent).toBe(SIN_CITA);
    expect(bancoFalso.creadas[0]).toMatchObject({ tipo: "verdadero_falso", opciones: ["Verdadero", "Falso"], estado: "aprobada" });
    expect(screen.getByRole("dialog")).toBeTruthy();
  });
});

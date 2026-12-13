// @vitest-environment jsdom
// Campana de avisos (HAC-26) contra el servidor falso de mocks/notificaciones.ts.
import { act, cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import listaEjemplo from "../../../contratos/ejemplos/lista_notificaciones.json";
import { manejadores } from "../../mocks/manejadores";
import { reiniciarNotificaciones } from "../../mocks/notificaciones";
import { abrirApp } from "../practica/pruebas-utiles";
import { Campana } from "./Campana";
import { MENSAJE_AVISO_NUEVO } from "./consultas";
import { montar } from "./pruebas";
import type { ListaNotificaciones, Notificacion } from "./tipos";

const servidor = setupServer(...manejadores);
let pedidos: string[] = [];
servidor.events.on("request:start", ({ request }) => {
  pedidos.push(`${request.method} ${new URL(request.url).pathname}`);
});

beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
beforeEach(() => {
  reiniciarNotificaciones();
  pedidos = [];
});
afterEach(() => {
  cleanup();
  servidor.resetHandlers();
});
afterAll(() => servidor.close());

const [RACHA, BIENVENIDA] = listaEjemplo.notificaciones as Notificacion[];

/** GET /v1/notificaciones con otra lista (sin_leer calculado). */
function conLista(avisos: Notificacion[]) {
  const cuerpo: ListaNotificaciones = { notificaciones: avisos, sin_leer: avisos.filter((a) => !a.leida).length };
  return http.get("*/v1/notificaciones", () => HttpResponse.json(cuerpo));
}

/** El botón del aviso (su nombre empieza por el título), no el de «Marcar como leído: …». */
const empiezaCon = (titulo: string) => (nombre: string) => nombre.startsWith(titulo);

const campana = (nombre: string | RegExp = /^Avisos/) => screen.findByRole("button", { name: nombre });

async function abrirCampana() {
  fireEvent.click(await campana("Avisos: 1 sin leer"));
  return screen.findByRole("dialog", { name: "Avisos" });
}

describe("campana de avisos", () => {
  it("muestra cuántos avisos hay sin leer y los lista, los nuevos marcados", async () => {
    montar(<Campana />);
    const boton = await campana("Avisos: 1 sin leer");
    expect(boton.textContent).toBe("1");
    expect(boton.getAttribute("aria-expanded")).toBe("false");

    fireEvent.click(boton);
    const panel = await screen.findByRole("dialog", { name: "Avisos" });
    expect(boton.getAttribute("aria-expanded")).toBe("true");
    expect(document.activeElement).toBe(within(panel).getByRole("heading", { name: "Avisos" }));
    const items = within(panel).getAllByRole("listitem");
    expect(items).toHaveLength(2);
    expect(within(items[0]!).getByText(RACHA!.titulo)).toBeTruthy();
    expect(within(items[0]!).getByText("Nuevo")).toBeTruthy();
    expect(within(items[1]!).getByText(BIENVENIDA!.titulo)).toBeTruthy();
    expect(within(items[1]!).queryByText("Nuevo")).toBeNull();
    expect(within(items[1]!).queryByRole("button", { name: /Marcar como leído/ })).toBeNull();
  });

  it("marcar como leído baja el globo y llama a la API", async () => {
    montar(<Campana />);
    const panel = await abrirCampana();
    fireEvent.click(within(panel).getByRole("button", { name: `Marcar como leído: ${RACHA!.titulo}` }));
    expect(await campana("Avisos")).toBeTruthy();
    expect(pedidos).toContain(`POST /v1/notificaciones/${RACHA!.id}/leida`);
    await waitFor(() => expect(within(panel).queryByText("Nuevo")).toBeNull());
  });

  it("tocar un aviso con ruta lo marca como leído, cierra la campana y lleva a esa ruta", async () => {
    montar(<Campana />, { ruta: "/perfil" });
    const panel = await abrirCampana();
    fireEvent.click(within(panel).getByRole("button", { name: empiezaCon(RACHA!.titulo) }));
    await waitFor(() => expect(screen.getByTestId("ubicacion").textContent).toBe("/inicio"));
    expect(screen.queryByRole("dialog")).toBeNull();
    await waitFor(() => expect(pedidos).toContain(`POST /v1/notificaciones/${RACHA!.id}/leida`));
    expect(await campana("Avisos")).toBeTruthy();
  });

  it("un aviso sin ruta solo se marca como leído", async () => {
    servidor.use(conLista([{ ...BIENVENIDA!, leida: false }]));
    montar(<Campana />, { ruta: "/perfil" });
    const panel = await abrirCampana();
    fireEvent.click(within(panel).getByRole("button", { name: empiezaCon(BIENVENIDA!.titulo) }));
    await waitFor(() => expect(pedidos).toContain(`POST /v1/notificaciones/${BIENVENIDA!.id}/leida`));
    expect(screen.getByTestId("ubicacion").textContent).toBe("/perfil");
    expect(screen.getByRole("dialog", { name: "Avisos" })).toBeTruthy();
  });

  it("ignora rutas que no son de la app", async () => {
    servidor.use(conLista([{ ...RACHA!, url: "//otro.ejemplo.test/x" }]));
    montar(<Campana />, { ruta: "/perfil" });
    const panel = await abrirCampana();
    fireEvent.click(within(panel).getByRole("button", { name: empiezaCon(RACHA!.titulo) }));
    await waitFor(() => expect(pedidos).toContain(`POST /v1/notificaciones/${RACHA!.id}/leida`));
    expect(screen.getByTestId("ubicacion").textContent).toBe("/perfil");
  });

  it("Escape o «Cerrar» cierran la lista y el foco vuelve a la campana", async () => {
    montar(<Campana />);
    await abrirCampana();
    fireEvent.keyDown(document, { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(document.activeElement).toBe(await campana("Avisos: 1 sin leer"));

    const panel = await abrirCampana();
    fireEvent.click(within(panel).getByRole("button", { name: "Cerrar avisos" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("un clic afuera cierra la lista", async () => {
    montar(<Campana />);
    await abrirCampana();
    fireEvent.mouseDown(document.body);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("marca todos como leídos con un pedido por aviso", async () => {
    const otro = { ...BIENVENIDA!, leida: false };
    let lista: Notificacion[] = [RACHA!, otro];
    servidor.use(
      http.get("*/v1/notificaciones", () =>
        HttpResponse.json({ notificaciones: lista, sin_leer: lista.filter((a) => !a.leida).length }),
      ),
      http.post("*/v1/notificaciones/:id/leida", ({ params }) => {
        lista = lista.map((a) => (a.id === params.id ? { ...a, leida: true } : a));
        return HttpResponse.json(lista.find((a) => a.id === params.id));
      }),
    );
    montar(<Campana />);
    fireEvent.click(await campana("Avisos: 2 sin leer"));
    const panel = await screen.findByRole("dialog", { name: "Avisos" });
    fireEvent.click(within(panel).getByRole("button", { name: "Marcar todos como leídos" }));
    expect(await campana("Avisos")).toBeTruthy();
    expect(pedidos.filter((p) => p.endsWith("/leida")).sort()).toEqual(
      [`POST /v1/notificaciones/${RACHA!.id}/leida`, `POST /v1/notificaciones/${otro.id}/leida`].sort(),
    );
    expect(within(panel).queryByRole("button", { name: "Marcar todos como leídos" })).toBeNull();
  });

  it("si marcar falla, el aviso vuelve a quedar sin leer y lo dice en español", async () => {
    servidor.use(
      http.post("*/v1/notificaciones/:id/leida", () =>
        HttpResponse.json(
          { error: { codigo: "NO_ENCONTRADO", mensaje: "No encontramos ese aviso.", reintentable: false } },
          { status: 404 },
        ),
      ),
    );
    montar(<Campana />);
    const panel = await abrirCampana();
    fireEvent.click(within(panel).getByRole("button", { name: `Marcar como leído: ${RACHA!.titulo}` }));
    expect((await within(panel).findByRole("alert")).textContent).toBe("No encontramos ese aviso.");
    expect(await campana("Avisos: 1 sin leer")).toBeTruthy();
  });

  it("sin avisos lo dice con tono amable", async () => {
    servidor.use(conLista([]));
    montar(<Campana />);
    fireEvent.click(await campana("Avisos"));
    const panel = await screen.findByRole("dialog", { name: "Avisos" });
    expect(await within(panel).findByText("No tienes avisos por ahora. ¡Sigue practicando!")).toBeTruthy();
  });

  it("si no puede cargar los avisos, deja reintentar", async () => {
    const sinPermiso = { error: { codigo: "SIN_PERMISO", mensaje: "Tu rol no permite hacer esto.", reintentable: false } };
    // Falla al cargar la campana y otra vez al abrir la lista (que reintenta sola); el tercer pedido sale bien.
    let fallos = 2;
    servidor.use(
      http.get("*/v1/notificaciones", () => {
        if (fallos-- > 0) return HttpResponse.json(sinPermiso, { status: 403 });
        return undefined;
      }),
    );
    montar(<Campana />);
    fireEvent.click(await campana("Avisos"));
    const panel = await screen.findByRole("dialog", { name: "Avisos" });
    expect(await within(panel).findByText("No pudimos cargar tus avisos.")).toBeTruthy();
    fireEvent.click(within(panel).getByRole("button", { name: "Reintentar" }));
    expect(await within(panel).findByText(RACHA!.titulo)).toBeTruthy();
    expect(await campana("Avisos: 1 sin leer")).toBeTruthy();
  });

  it("el admin también tiene campana", async () => {
    montar(<Campana />, { rol: "admin", ruta: "/panel" });
    fireEvent.click(await campana("Avisos"));
    const panel = await screen.findByRole("dialog", { name: "Avisos" });
    expect(await within(panel).findByText(BIENVENIDA!.titulo)).toBeTruthy();
    expect(within(panel).queryByText(RACHA!.titulo)).toBeNull();
  });

  it("cuando el service worker avisa de un push, refresca la campana", async () => {
    const sw = new EventTarget();
    Object.defineProperty(navigator, "serviceWorker", { value: sw, configurable: true });
    try {
      let lista: Notificacion[] = [BIENVENIDA!];
      servidor.use(
        http.get("*/v1/notificaciones", () =>
          HttpResponse.json({ notificaciones: lista, sin_leer: lista.filter((a) => !a.leida).length }),
        ),
      );
      montar(<Campana />);
      expect(await campana("Avisos")).toBeTruthy();
      lista = [RACHA!, BIENVENIDA!];
      act(() => {
        sw.dispatchEvent(new MessageEvent("message", { data: { tipo: MENSAJE_AVISO_NUEVO } }));
      });
      expect(await campana("Avisos: 1 sin leer")).toBeTruthy();
    } finally {
      Reflect.deleteProperty(navigator, "serviceWorker");
    }
  });

  it("aparece en el marco de la app (cabecera del celular y barra lateral)", async () => {
    abrirApp("/inicio");
    await waitFor(() => expect(screen.getAllByRole("button", { name: "Avisos: 1 sin leer" })).toHaveLength(2));
  });
});

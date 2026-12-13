// @vitest-environment jsdom
// Preferencias de avisos en 07 · Perfil (HAC-26) contra el servidor falso de mocks/notificaciones.ts.
import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import noDisponible from "../../../contratos/ejemplos/error.no_disponible.json";
import { manejadores } from "../../mocks/manejadores";
import { reiniciarNotificaciones } from "../../mocks/notificaciones";
import { config } from "../config";
import { abrirApp } from "../practica/pruebas-utiles";
import { MENSAJE_PUSH_MOCKS, MENSAJE_PUSH_NO_DISPONIBLE, PreferenciasAvisos } from "./PreferenciasAvisos";
import { MENSAJES_PUSH } from "./push";
import { montar } from "./pruebas";
import type { PreferenciasNotificacion } from "./tipos";

const servidor = setupServer(...manejadores);
type Pedido = { metodo: string; ruta: string; cuerpo: unknown };
let pedidos: Pedido[] = [];
servidor.events.on("request:start", async ({ request }) => {
  const texto = await request.clone().text();
  pedidos.push({ metodo: request.method, ruta: new URL(request.url).pathname, cuerpo: texto ? JSON.parse(texto) : null });
});

beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
beforeEach(() => {
  reiniciarNotificaciones();
  pedidos = [];
});
afterEach(() => {
  cleanup();
  servidor.resetHandlers();
  quitarPush();
  config.usarMocks = false;
});
afterAll(() => servidor.close());

const de = (metodo: string, ruta: string) => pedidos.filter((p) => p.metodo === metodo && p.ruta === ruta);
const PREFERENCIAS = "/v1/notificaciones/preferencias";
const SUSCRIPCION = "/v1/notificaciones/suscripcion";

function conPreferencias(p: PreferenciasNotificacion) {
  return http.get(`*${PREFERENCIAS}`, () => HttpResponse.json(p));
}

// --- Un navegador con push, falso: Notification, PushManager y el service worker de public/sw.js. ---

const SUSCRIPCION_JSON = {
  endpoint: "https://push.ejemplo.test/suscripciones/abc123-ejemplo",
  expirationTime: null,
  keys: { p256dh: "BPrueba-p256dh-de-ejemplo", auth: "auth-de-ejemplo" },
};

function suscripcionFalsa(llave: ArrayBuffer | null = null) {
  return {
    endpoint: SUSCRIPCION_JSON.endpoint,
    options: { applicationServerKey: llave, userVisibleOnly: true },
    toJSON: () => SUSCRIPCION_JSON,
    unsubscribe: vi.fn(async () => true),
  };
}

type OpcionesPush = { permiso?: NotificationPermission; respuesta?: NotificationPermission; actual?: ReturnType<typeof suscripcionFalsa> | null };

function ponerPush({ permiso = "default", respuesta = "granted", actual = null }: OpcionesPush = {}) {
  let suscripcion = actual;
  const notificacion = {
    permission: permiso,
    requestPermission: vi.fn(async () => {
      notificacion.permission = respuesta;
      return respuesta;
    }),
  };
  const pushManager = {
    getSubscription: vi.fn(async () => suscripcion),
    subscribe: vi.fn(async (opciones: PushSubscriptionOptionsInit) => {
      suscripcion = suscripcionFalsa((opciones.applicationServerKey as Uint8Array).buffer as ArrayBuffer);
      return suscripcion;
    }),
  };
  const registro = { pushManager };
  const sw = Object.assign(new EventTarget(), { ready: Promise.resolve(registro), getRegistration: async () => registro });
  Object.defineProperty(window, "Notification", { value: notificacion, configurable: true });
  Object.defineProperty(window, "PushManager", { value: class {}, configurable: true });
  Object.defineProperty(navigator, "serviceWorker", { value: sw, configurable: true });
  return { notificacion, pushManager, actual: () => suscripcion };
}

function quitarPush() {
  Reflect.deleteProperty(window, "Notification");
  Reflect.deleteProperty(window, "PushManager");
  Reflect.deleteProperty(navigator, "serviceWorker");
}

const interruptor = (nombre: RegExp) => screen.findByRole("switch", { name: nombre });
const RECORDATORIO = /Recordatorio diario/;
const PUSH = /Avisos en este dispositivo/;

describe("preferencias de avisos", () => {
  it("muestra las preferencias guardadas", async () => {
    montar(<PreferenciasAvisos />);
    const recordatorio = (await interruptor(RECORDATORIO)) as HTMLInputElement;
    expect(recordatorio.checked).toBe(true);
    const hora = screen.getByRole("combobox", { name: "Hora del recordatorio (hora de Colombia)" }) as HTMLSelectElement;
    expect(hora.value).toBe("7");
    expect(within(hora).getByRole("option", { selected: true }).textContent).toBe("7:00 a. m.");
    expect(within(hora).getAllByRole("option")).toHaveLength(25);
    expect(screen.getByText(/te avisamos desde las 6:00 p\. m\./)).toBeTruthy();
  });

  it("sin push en el navegador, el interruptor queda apagado y lo explica", async () => {
    montar(<PreferenciasAvisos />);
    const push = (await interruptor(PUSH)) as HTMLInputElement;
    expect(push.checked).toBe(false);
    expect(push.disabled).toBe(true);
    expect(screen.getByText(MENSAJES_PUSH.sin_soporte)).toBeTruthy();
    expect(de("GET", "/v1/notificaciones/clave")).toHaveLength(0);
  });

  it("apagar el recordatorio guarda las tres preferencias", async () => {
    montar(<PreferenciasAvisos />);
    fireEvent.click(await interruptor(RECORDATORIO));
    expect(await screen.findByText("Listo. Ya no te enviaremos el recordatorio diario.")).toBeTruthy();
    expect(de("PUT", PREFERENCIAS).map((p) => p.cuerpo)).toEqual([
      { recordatorio_activo: false, hora_recordatorio: 7, push_activo: false },
    ]);
    expect(((await interruptor(RECORDATORIO)) as HTMLInputElement).checked).toBe(false);
    expect((screen.getByRole("combobox") as HTMLSelectElement).disabled).toBe(true);
  });

  it("cambiar la hora la guarda, y «Sin hora» la quita", async () => {
    montar(<PreferenciasAvisos />);
    await interruptor(RECORDATORIO);
    fireEvent.change(screen.getByRole("combobox"), { target: { value: "19" } });
    expect(await screen.findByText("Listo. Te recordaremos a las 7:00 p. m.")).toBeTruthy();
    fireEvent.change(screen.getByRole("combobox"), { target: { value: "" } });
    expect(await screen.findByText("Listo. Quitamos la hora del recordatorio.")).toBeTruthy();
    expect(screen.getByText("Elige una hora para recibir el recordatorio.")).toBeTruthy();
    expect(de("PUT", PREFERENCIAS).map((p) => (p.cuerpo as PreferenciasNotificacion).hora_recordatorio)).toEqual([19, null]);
  });

  it("si no puede guardar, lo dice y deja todo como estaba", async () => {
    servidor.use(
      http.put(`*${PREFERENCIAS}`, () =>
        HttpResponse.json({ error: { codigo: "VALIDACION", mensaje: "Revisa los datos enviados.", reintentable: false } }, { status: 422 }),
      ),
    );
    montar(<PreferenciasAvisos />);
    fireEvent.click(await interruptor(RECORDATORIO));
    expect((await screen.findByRole("alert")).textContent).toBe("Revisa los datos enviados.");
    expect(((await interruptor(RECORDATORIO)) as HTMLInputElement).checked).toBe(true);
  });

  it("si no puede cargar, deja reintentar", async () => {
    const sinPermiso = { error: { codigo: "SIN_PERMISO", mensaje: "Tu rol no permite hacer esto.", reintentable: false } };
    servidor.use(http.get(`*${PREFERENCIAS}`, () => HttpResponse.json(sinPermiso, { status: 403 }), { once: true }));
    montar(<PreferenciasAvisos />);
    expect(await screen.findByText("No pudimos cargar tus avisos")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    expect(await interruptor(RECORDATORIO)).toBeTruthy();
  });

  it("activa los push: permiso, llave, suscripción del navegador y preferencia", async () => {
    const push = ponerPush();
    montar(<PreferenciasAvisos />);
    const boton = (await interruptor(PUSH)) as HTMLInputElement;
    await waitFor(() => expect(boton.disabled).toBe(false));
    fireEvent.click(boton);
    expect(await screen.findByText("¡Listo! Te avisaremos también en este dispositivo.")).toBeTruthy();
    expect(push.notificacion.requestPermission).toHaveBeenCalledTimes(1);
    const [opciones] = push.pushManager.subscribe.mock.calls[0]!;
    expect(opciones.userVisibleOnly).toBe(true);
    expect(opciones.applicationServerKey).toBeInstanceOf(Uint8Array);
    expect(de("POST", SUSCRIPCION).map((p) => p.cuerpo)).toEqual([SUSCRIPCION_JSON]);
    expect(de("PUT", PREFERENCIAS).map((p) => p.cuerpo)).toEqual([
      { recordatorio_activo: true, hora_recordatorio: 7, push_activo: true },
    ]);
    expect(((await interruptor(PUSH)) as HTMLInputElement).checked).toBe(true);
  });

  it("si el navegador niega el permiso, no guarda nada y explica cómo permitirlo", async () => {
    const push = ponerPush({ respuesta: "denied" });
    montar(<PreferenciasAvisos />);
    const boton = (await interruptor(PUSH)) as HTMLInputElement;
    await waitFor(() => expect(boton.disabled).toBe(false));
    fireEvent.click(boton);
    expect((await screen.findByRole("alert")).textContent).toBe(MENSAJES_PUSH.permiso_negado);
    expect(push.pushManager.subscribe).not.toHaveBeenCalled();
    expect(de("POST", SUSCRIPCION)).toHaveLength(0);
    expect(de("PUT", PREFERENCIAS)).toHaveLength(0);
    expect(boton.checked).toBe(false);
  });

  it("si la API no acepta el servicio push del navegador, lo dice y no prende la preferencia", async () => {
    const mensaje = "No reconocemos el servicio de avisos de este navegador. Prueba con otro navegador.";
    ponerPush();
    servidor.use(
      http.post(`*${SUSCRIPCION}`, () =>
        HttpResponse.json({ error: { codigo: "VALIDACION", mensaje, reintentable: false } }, { status: 422 }),
      ),
    );
    montar(<PreferenciasAvisos />);
    const boton = (await interruptor(PUSH)) as HTMLInputElement;
    await waitFor(() => expect(boton.disabled).toBe(false));
    fireEvent.click(boton);
    expect((await screen.findByRole("alert")).textContent).toBe(mensaje);
    expect(de("PUT", PREFERENCIAS)).toHaveLength(0);
    expect(boton.checked).toBe(false);
  });

  it("sin llaves VAPID en la API (NO_DISPONIBLE), el interruptor queda apagado con una nota", async () => {
    ponerPush();
    servidor.use(http.get("*/v1/notificaciones/clave", () => HttpResponse.json(noDisponible, { status: 503 })));
    montar(<PreferenciasAvisos />);
    expect(await screen.findByText(MENSAJE_PUSH_NO_DISPONIBLE)).toBeTruthy();
    expect(((await interruptor(PUSH)) as HTMLInputElement).disabled).toBe(true);
    expect(de("GET", "/v1/notificaciones/clave")).toHaveLength(1); // NO_DISPONIBLE no se reintenta
  });

  it("apagar los push borra la suscripción de este navegador y guarda la preferencia", async () => {
    const actual = suscripcionFalsa();
    ponerPush({ permiso: "granted", actual });
    servidor.use(conPreferencias({ recordatorio_activo: true, hora_recordatorio: 7, push_activo: true }));
    montar(<PreferenciasAvisos />);
    const boton = (await interruptor(PUSH)) as HTMLInputElement;
    expect(boton.checked).toBe(true);
    fireEvent.click(boton);
    expect(await screen.findByText("Listo. Ya no te enviaremos avisos push.")).toBeTruthy();
    expect(de("DELETE", SUSCRIPCION).map((p) => p.cuerpo)).toEqual([SUSCRIPCION_JSON]);
    expect(actual.unsubscribe).toHaveBeenCalledTimes(1);
    expect(de("PUT", PREFERENCIAS).map((p) => p.cuerpo)).toEqual([
      { recordatorio_activo: true, hora_recordatorio: 7, push_activo: false },
    ]);
  });

  it("con push activo pero sin suscripción en este navegador, ofrece recibirlos aquí", async () => {
    const push = ponerPush({ permiso: "granted" });
    servidor.use(conPreferencias({ recordatorio_activo: true, hora_recordatorio: 7, push_activo: true }));
    montar(<PreferenciasAvisos />);
    expect(await screen.findByText("Este dispositivo todavía no recibe tus avisos.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Recibirlos aquí" }));
    expect(await screen.findByText("¡Listo! Este dispositivo también recibirá tus avisos.")).toBeTruthy();
    expect(push.notificacion.requestPermission).not.toHaveBeenCalled();
    expect(de("POST", SUSCRIPCION).map((p) => p.cuerpo)).toEqual([SUSCRIPCION_JSON]);
    expect(de("PUT", PREFERENCIAS)).toHaveLength(0);
    expect(screen.queryByRole("button", { name: "Recibirlos aquí" })).toBeNull();
  });

  it("en modo de prueba (mocks) guarda la elección sin tocar el navegador", async () => {
    config.usarMocks = true;
    montar(<PreferenciasAvisos />);
    const boton = (await interruptor(PUSH)) as HTMLInputElement;
    expect(boton.disabled).toBe(false);
    fireEvent.click(boton);
    await waitFor(() => expect(de("PUT", PREFERENCIAS)).toHaveLength(1));
    expect((de("PUT", PREFERENCIAS)[0]!.cuerpo as PreferenciasNotificacion).push_activo).toBe(true);
    expect(de("GET", "/v1/notificaciones/clave")).toHaveLength(0);
    expect(de("POST", SUSCRIPCION)).toHaveLength(0);
    expect(screen.getAllByText(MENSAJE_PUSH_MOCKS).length).toBeGreaterThan(0);
  });

  it("aparece en 07 · Perfil", async () => {
    abrirApp("/perfil");
    expect(await screen.findByRole("heading", { level: 2, name: "Avisos" })).toBeTruthy();
    expect(await interruptor(RECORDATORIO)).toBeTruthy();
  });
});

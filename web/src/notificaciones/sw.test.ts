// public/sw.js (HAC-26 y HAC-40), cargado en un `self` falso: muestra el aviso del push y abre su ruta al tocarlo.
import { describe, expect, it, vi } from "vitest";
import CODIGO from "../../public/sw.js?raw";
import { MENSAJE_AVISO_NUEVO } from "./consultas";

const ORIGEN = "https://app.ejemplo.test";

type Oyente = (evento: Record<string, unknown>) => void;
type Pestana = { url: string; focus: ReturnType<typeof vi.fn>; navigate: ReturnType<typeof vi.fn>; postMessage: ReturnType<typeof vi.fn> };

function pestana(url: string): Pestana {
  return { url, focus: vi.fn(async () => undefined), navigate: vi.fn(async () => undefined), postMessage: vi.fn() };
}

function cargar(pestanas: Pestana[] = []) {
  const oyentes = new Map<string, Oyente>();
  const self = {
    location: { origin: ORIGEN },
    addEventListener: (tipo: string, oyente: Oyente) => oyentes.set(tipo, oyente),
    skipWaiting: vi.fn(),
    registration: { showNotification: vi.fn(async (_titulo: string, _opciones: NotificationOptions) => undefined) },
    clients: { claim: vi.fn(async () => undefined), matchAll: vi.fn(async () => pestanas), openWindow: vi.fn(async () => null) },
  };
  new Function("self", CODIGO)(self);

  /** Dispara un evento y espera lo que el service worker pasó a waitUntil. */
  async function disparar(tipo: string, datos: Record<string, unknown> = {}) {
    let espera: Promise<unknown> = Promise.resolve();
    oyentes.get(tipo)!({ ...datos, waitUntil: (p: Promise<unknown>) => (espera = p) });
    await espera;
  }
  return { self, disparar, oyentes };
}

const datosPush = (valor: unknown) => ({
  json: () => (typeof valor === "string" ? JSON.parse(valor) : valor),
  text: () => (typeof valor === "string" ? valor : JSON.stringify(valor)),
});

const AVISO = {
  id: "2b3c4d5e-6f70-4a81-9b2c-3d4e5f6a7b8c",
  tipo: "racha_en_riesgo",
  titulo: "¡Tu racha de 12 días está en riesgo!",
  cuerpo: "Practica un reto antes de la medianoche para no perderla.",
  url: "/inicio",
};

describe("service worker", () => {
  it("no intercepta pedidos: solo escucha install, activate, push y notificationclick", () => {
    const { oyentes } = cargar();
    expect([...oyentes.keys()].sort()).toEqual(["activate", "install", "notificationclick", "push"]);
  });

  it("muestra el aviso del push y refresca las pestañas abiertas", async () => {
    const abierta = pestana(`${ORIGEN}/perfil`);
    const { self, disparar } = cargar([abierta]);
    await disparar("push", { data: datosPush(AVISO) });
    expect(self.registration.showNotification).toHaveBeenCalledWith(
      AVISO.titulo,
      expect.objectContaining({ body: AVISO.cuerpo, tag: "racha_en_riesgo", lang: "es-CO", data: { url: "/inicio" } }),
    );
    expect(abierta.postMessage).toHaveBeenCalledWith({ tipo: MENSAJE_AVISO_NUEVO });
  });

  it("nunca guarda una ruta externa en el aviso", async () => {
    const { self, disparar } = cargar();
    for (const url of ["https://otro.ejemplo.test", "//otro.ejemplo.test", "/\\otro.ejemplo.test", null]) {
      await disparar("push", { data: datosPush({ ...AVISO, url }) });
    }
    const rutas = self.registration.showNotification.mock.calls.map(([, opciones]) => (opciones.data as { url: string }).url);
    expect(rutas).toEqual(["/", "/", "/", "/"]);
  });

  it("sin datos o con texto plano, igual muestra algo con el nombre de la app", async () => {
    const { self, disparar } = cargar();
    await disparar("push", { data: null });
    await disparar("push", { data: datosPush("Hola, esto no es JSON") });
    expect(self.registration.showNotification.mock.calls.map(([titulo, o]) => [titulo, o.body])).toEqual([
      ["Cuidadores Play", ""],
      ["Cuidadores Play", "Hola, esto no es JSON"],
    ]);
  });

  it("al tocar el aviso, enfoca la pestaña abierta y la lleva a la ruta", async () => {
    const abierta = pestana(`${ORIGEN}/perfil`);
    const { self, disparar } = cargar([pestana("https://otro.ejemplo.test/"), abierta]);
    const notification = { close: vi.fn(), data: { url: "/inicio" } };
    await disparar("notificationclick", { notification });
    expect(notification.close).toHaveBeenCalled();
    expect(abierta.focus).toHaveBeenCalled();
    expect(abierta.navigate).toHaveBeenCalledWith(`${ORIGEN}/inicio`);
    expect(self.clients.openWindow).not.toHaveBeenCalled();
  });

  it("sin pestañas abiertas, abre la app en la ruta del aviso (o en la raíz si no es interna)", async () => {
    const { self, disparar } = cargar();
    await disparar("notificationclick", { notification: { close: vi.fn(), data: { url: "/inicio" } } });
    await disparar("notificationclick", { notification: { close: vi.fn(), data: { url: "https://otro.ejemplo.test" } } });
    expect(self.clients.openWindow.mock.calls).toEqual([[`${ORIGEN}/inicio`], [`${ORIGEN}/`]]);
  });

  it("se activa enseguida y toma las pestañas abiertas", async () => {
    const { self, disparar, oyentes } = cargar();
    oyentes.get("install")!({});
    expect(self.skipWaiting).toHaveBeenCalled();
    await disparar("activate");
    expect(self.clients.claim).toHaveBeenCalled();
  });
});

// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  base64UrlABytes,
  ErrorPush,
  registrarServiceWorker,
  registroActivo,
  soportaPush,
  suscribirEsteNavegador,
  suscripcionActual,
} from "./push";

afterEach(() => {
  Reflect.deleteProperty(window, "Notification");
  Reflect.deleteProperty(window, "PushManager");
  Reflect.deleteProperty(navigator, "serviceWorker");
});

const LLAVE = "AQIDBA"; // bytes 1, 2, 3, 4
const OTRA_LLAVE = "BQYHCA"; // bytes 5, 6, 7, 8

function suscripcion(llave: string) {
  return {
    options: { applicationServerKey: base64UrlABytes(llave).buffer },
    toJSON: () => ({ endpoint: "https://push.ejemplo.test/s/1", expirationTime: null, keys: { p256dh: "p", auth: "a" } }),
    unsubscribe: vi.fn(async () => true),
  };
}

function navegador({ permiso = "granted" as NotificationPermission, actual = null as ReturnType<typeof suscripcion> | null, subscribe = vi.fn() } = {}) {
  const pushManager = { getSubscription: vi.fn(async () => actual), subscribe };
  const registro = { pushManager };
  const sw = { ready: Promise.resolve(registro), getRegistration: async () => registro, register: vi.fn(async () => registro) };
  Object.defineProperty(window, "Notification", {
    value: { permission: permiso, requestPermission: vi.fn(async () => permiso) },
    configurable: true,
  });
  Object.defineProperty(window, "PushManager", { value: class {}, configurable: true });
  Object.defineProperty(navigator, "serviceWorker", { value: sw, configurable: true });
  return { pushManager, sw };
}

describe("push en el navegador", () => {
  it("convierte la llave VAPID de base64url a bytes", () => {
    expect([...base64UrlABytes("AQID")]).toEqual([1, 2, 3]);
    expect([...base64UrlABytes("-_8")]).toEqual([251, 255]);
    expect([...base64UrlABytes("AQ")]).toEqual([1]);
  });

  it("sin service worker ni PushManager no hay push", async () => {
    expect(soportaPush()).toBe(false);
    await expect(suscripcionActual()).resolves.toBeNull();
    await expect(suscribirEsteNavegador(LLAVE)).rejects.toMatchObject({ motivo: "sin_soporte" });
  });

  it("si ya está suscrito con la misma llave, reutiliza la suscripción", async () => {
    const actual = suscripcion(LLAVE);
    const { pushManager } = navegador({ actual });
    await expect(suscribirEsteNavegador(LLAVE)).resolves.toEqual({
      endpoint: "https://push.ejemplo.test/s/1",
      expirationTime: null,
      keys: { p256dh: "p", auth: "a" },
    });
    expect(pushManager.subscribe).not.toHaveBeenCalled();
    expect(actual.unsubscribe).not.toHaveBeenCalled();
  });

  it("si la API cambió de llave, se desuscribe y vuelve a suscribirse", async () => {
    const vieja = suscripcion(OTRA_LLAVE);
    const subscribe = vi.fn(async () => suscripcion(LLAVE));
    navegador({ actual: vieja, subscribe });
    await suscribirEsteNavegador(LLAVE);
    expect(vieja.unsubscribe).toHaveBeenCalledTimes(1);
    expect(subscribe).toHaveBeenCalledWith({ userVisibleOnly: true, applicationServerKey: base64UrlABytes(LLAVE) });
  });

  it("si el navegador bloquea la suscripción, lo trata como permiso negado", async () => {
    const subscribe = vi.fn(async () => {
      throw new DOMException("bloqueado", "NotAllowedError");
    });
    navegador({ subscribe });
    const error = await suscribirEsteNavegador(LLAVE).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ErrorPush);
    expect(error).toMatchObject({ motivo: "permiso_negado" });
  });

  it("si nunca queda listo el service worker, avisa en vez de quedarse esperando", async () => {
    Object.defineProperty(navigator, "serviceWorker", { value: { ready: new Promise(() => {}) }, configurable: true });
    await expect(registroActivo(10)).rejects.toMatchObject({ motivo: "sin_service_worker" });
  });

  it("registra /sw.js con alcance en la raíz", async () => {
    const { sw } = navegador();
    registrarServiceWorker("/");
    if (document.readyState !== "complete") window.dispatchEvent(new Event("load"));
    await vi.waitFor(() => expect(sw.register).toHaveBeenCalledWith("/sw.js", { scope: "/" }));
  });
});

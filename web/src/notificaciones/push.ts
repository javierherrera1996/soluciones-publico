// Push en el navegador: registrar public/sw.js, pedir permiso y suscribirse con la llave VAPID de la API.
import type { SuscripcionPush } from "./tipos";

/** Por qué no se pudo activar el push en este navegador. */
export type MotivoPush = "sin_soporte" | "permiso_negado" | "sin_service_worker" | "fallo";

export class ErrorPush extends Error {
  override readonly name = "ErrorPush";

  constructor(readonly motivo: MotivoPush, mensaje: string) {
    super(mensaje);
  }
}

export const MENSAJES_PUSH: Record<MotivoPush, string> = {
  sin_soporte: "Este navegador no permite avisos push. Igual verás tus avisos en la campana.",
  permiso_negado:
    "El navegador tiene bloqueados los avisos de esta página. Permítelos en la configuración del navegador y vuelve a intentarlo.",
  sin_service_worker: "No pudimos preparar los avisos en este navegador. Recarga la página e intenta de nuevo.",
  fallo: "No pudimos activar los avisos en este dispositivo. Intenta de nuevo.",
};

/** Lo mínimo para el push: service worker, PushManager y el permiso de notificaciones. */
export function soportaPush(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof navigator !== "undefined" &&
    "serviceWorker" in navigator &&
    "PushManager" in window &&
    "Notification" in window
  );
}

/** Llave VAPID en base64url (como la entrega GET /v1/notificaciones/clave) → bytes para applicationServerKey. */
export function base64UrlABytes(texto: string): Uint8Array<ArrayBuffer> {
  const base64 = (texto + "=".repeat((4 - (texto.length % 4)) % 4)).replace(/-/g, "+").replace(/_/g, "/");
  const binario = atob(base64);
  const bytes = new Uint8Array(binario.length);
  for (let i = 0; i < binario.length; i++) bytes[i] = binario.charCodeAt(i);
  return bytes;
}

function mismosBytes(a: ArrayBuffer | null | undefined, b: Uint8Array): boolean {
  if (!a || a.byteLength !== b.byteLength) return false;
  const vista = new Uint8Array(a);
  return vista.every((byte, i) => byte === b[i]);
}

const ESPERA_SERVICE_WORKER = 10_000;

/** El registro de public/sw.js, ya activo. Lo registra main.tsx; si tarda más de 10 s, ErrorPush. */
export async function registroActivo(espera = ESPERA_SERVICE_WORKER): Promise<ServiceWorkerRegistration> {
  let temporizador: ReturnType<typeof setTimeout> | undefined;
  const tarde = new Promise<never>((_, rechazar) => {
    temporizador = setTimeout(
      () => rechazar(new ErrorPush("sin_service_worker", MENSAJES_PUSH.sin_service_worker)),
      espera,
    );
  });
  try {
    return await Promise.race([navigator.serviceWorker.ready, tarde]);
  } finally {
    clearTimeout(temporizador);
  }
}

/** La suscripción de este navegador, o null si no tiene (o si no hay push). No pide permiso. */
export async function suscripcionActual(): Promise<PushSubscription | null> {
  if (!soportaPush()) return null;
  const registro = await navigator.serviceWorker.getRegistration();
  return (await registro?.pushManager.getSubscription()) ?? null;
}

/** PushSubscription.toJSON() en el formato del contrato. */
export function aSuscripcion(s: PushSubscription): SuscripcionPush {
  const { endpoint, expirationTime, keys } = s.toJSON();
  if (!endpoint || !keys?.p256dh || !keys.auth) throw new ErrorPush("fallo", MENSAJES_PUSH.fallo);
  return { endpoint, expirationTime: expirationTime ?? null, keys: { p256dh: keys.p256dh, auth: keys.auth } };
}

/**
 * Pide el permiso de notificaciones si todavía no lo tiene. Va primero, apenas la persona toca el interruptor:
 * algunos navegadores solo lo muestran como respuesta directa a un toque. Lanza ErrorPush.
 */
export async function pedirPermiso(): Promise<void> {
  if (!soportaPush()) throw new ErrorPush("sin_soporte", MENSAJES_PUSH.sin_soporte);
  const permiso = Notification.permission === "granted" ? "granted" : await Notification.requestPermission();
  if (permiso !== "granted") throw new ErrorPush("permiso_negado", MENSAJES_PUSH.permiso_negado);
}

/**
 * Suscribe este navegador con la llave VAPID (pide el permiso si aún no lo tiene). Si ya estaba suscrito con
 * otra llave (la API cambió de llaves), se desuscribe y vuelve a suscribirse. Lanza ErrorPush.
 */
export async function suscribirEsteNavegador(clavePublica: string): Promise<SuscripcionPush> {
  await pedirPermiso();

  const registro = await registroActivo();
  const llave = base64UrlABytes(clavePublica);
  let suscripcion = await registro.pushManager.getSubscription();
  if (suscripcion && !mismosBytes(suscripcion.options.applicationServerKey, llave)) {
    await suscripcion.unsubscribe();
    suscripcion = null;
  }
  try {
    suscripcion ??= await registro.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: llave });
  } catch (error) {
    if (error instanceof DOMException && error.name === "NotAllowedError") {
      throw new ErrorPush("permiso_negado", MENSAJES_PUSH.permiso_negado);
    }
    throw new ErrorPush("fallo", MENSAJES_PUSH.fallo);
  }
  return aSuscripcion(suscripcion);
}

/**
 * Registra public/sw.js (avisos push y app instalable) cuando la página termina de cargar.
 * main.tsx no lo llama con VITE_USE_MOCKS=true: MSW usa su propio service worker en el mismo alcance.
 */
export function registrarServiceWorker(base: string = import.meta.env.BASE_URL): void {
  if (typeof navigator === "undefined" || !("serviceWorker" in navigator)) return;
  const registrar = () => {
    navigator.serviceWorker.register(`${base}sw.js`, { scope: base }).catch((error: unknown) => {
      console.warn("No se pudo registrar el service worker de los avisos.", error);
    });
  };
  if (document.readyState === "complete") registrar();
  else window.addEventListener("load", registrar, { once: true });
}

// Servidor falso de los avisos (HAC-26; SPEC §5.1): campana, preferencias, llave VAPID y suscripción push.
// Guarda el estado en memoria, por rol, para que marcar como leído o cambiar las preferencias se note en la app.
import { http, HttpResponse } from "msw";
import clavePush from "../../contratos/ejemplos/clave_push.json";
import noAutenticado from "../../contratos/ejemplos/error.no_autenticado.json";
import listaEjemplo from "../../contratos/ejemplos/lista_notificaciones.json";
import preferenciasEjemplo from "../../contratos/ejemplos/preferencias_notificacion.json";
import type { Rol } from "../src/lib/tipos";
import type { Notificacion, PreferenciasNotificacion, SuscripcionPush } from "../src/notificaciones/tipos";
import { rolDeTokenSimulado } from "../src/sesion/fuentes";

type Estado = { avisos: Notificacion[]; preferencias: PreferenciasNotificacion; suscripciones: Set<string> };

const AVISOS = listaEjemplo.notificaciones as Notificacion[];

function estadoInicial(rol: Rol): Estado {
  return {
    // Quien practica ve el ejemplo completo; el admin no practica: solo la bienvenida.
    avisos: structuredClone(rol === "usuario" ? AVISOS : AVISOS.filter((a) => a.tipo === "sistema")),
    preferencias: { ...preferenciasEjemplo },
    suscripciones: new Set(),
  };
}

let estados: Record<Rol, Estado> = { usuario: estadoInicial("usuario"), admin: estadoInicial("admin") };

/** Vuelve al estado de los ejemplos de contratos/ (para las pruebas). */
export function reiniciarNotificaciones() {
  estados = { usuario: estadoInicial("usuario"), admin: estadoInicial("admin") };
}

const error = (codigo: string, mensaje: string, status: number) =>
  HttpResponse.json({ error: { codigo, mensaje, reintentable: false } }, { status });

/** El estado de quien llama, o el 401 si no hay sesión simulada. Los dos roles usan los avisos. */
function estadoDe(request: Request): Estado | Response {
  const rol = rolDeTokenSimulado((request.headers.get("Authorization") ?? "").replace(/^Bearer\s+/i, ""));
  return rol ? estados[rol] : HttpResponse.json(noAutenticado, { status: 401 });
}

const lista = (e: Estado) => ({ notificaciones: e.avisos, sin_leer: e.avisos.filter((a) => !a.leida).length });

function esPreferencias(cuerpo: unknown): cuerpo is PreferenciasNotificacion {
  if (typeof cuerpo !== "object" || cuerpo === null) return false;
  const p = cuerpo as Record<string, unknown>;
  const hora = p.hora_recordatorio;
  return (
    Object.keys(p).length === 3 &&
    typeof p.recordatorio_activo === "boolean" &&
    typeof p.push_activo === "boolean" &&
    (hora === null || (Number.isInteger(hora) && (hora as number) >= 0 && (hora as number) <= 23))
  );
}

function esSuscripcion(cuerpo: unknown): cuerpo is SuscripcionPush {
  const s = cuerpo as Partial<SuscripcionPush> | null;
  return (
    typeof s?.endpoint === "string" &&
    s.endpoint.startsWith("https://") &&
    typeof s.keys?.p256dh === "string" &&
    typeof s.keys.auth === "string"
  );
}

const leerJson = (request: Request) => request.json().catch(() => null);
const sinContenido = () => new HttpResponse(null, { status: 204 });

export const manejadoresNotificaciones = [
  http.get("*/v1/notificaciones", ({ request }) => {
    const e = estadoDe(request);
    return e instanceof Response ? e : HttpResponse.json(lista(e));
  }),

  http.post("*/v1/notificaciones/:id/leida", ({ request, params }) => {
    const e = estadoDe(request);
    if (e instanceof Response) return e;
    const aviso = e.avisos.find((a) => a.id === params.id);
    if (!aviso) return error("NO_ENCONTRADO", "No encontramos ese aviso.", 404);
    aviso.leida = true;
    return HttpResponse.json(aviso);
  }),

  http.get("*/v1/notificaciones/preferencias", ({ request }) => {
    const e = estadoDe(request);
    return e instanceof Response ? e : HttpResponse.json(e.preferencias);
  }),

  http.put("*/v1/notificaciones/preferencias", async ({ request }) => {
    const e = estadoDe(request);
    if (e instanceof Response) return e;
    const cuerpo = await leerJson(request);
    if (!esPreferencias(cuerpo)) return error("VALIDACION", "Revisa los datos enviados.", 422);
    e.preferencias = { ...cuerpo };
    return HttpResponse.json(e.preferencias);
  }),

  http.get("*/v1/notificaciones/clave", ({ request }) => {
    const e = estadoDe(request);
    return e instanceof Response ? e : HttpResponse.json(clavePush);
  }),

  http.post("*/v1/notificaciones/suscripcion", async ({ request }) => {
    const e = estadoDe(request);
    if (e instanceof Response) return e;
    const cuerpo = await leerJson(request);
    if (!esSuscripcion(cuerpo)) return error("VALIDACION", "Revisa los datos enviados.", 422);
    e.suscripciones.add(cuerpo.endpoint);
    return sinContenido();
  }),

  http.delete("*/v1/notificaciones/suscripcion", async ({ request }) => {
    const e = estadoDe(request);
    if (e instanceof Response) return e;
    const cuerpo = await leerJson(request);
    if (!esSuscripcion(cuerpo)) return error("VALIDACION", "Revisa los datos enviados.", 422);
    e.suscripciones.delete(cuerpo.endpoint);
    return sinContenido();
  }),
];

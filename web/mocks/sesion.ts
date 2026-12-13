// Servidor falso de la sesión diaria y del progreso por dimensión (agente T; SPEC §8.5 y §8.6).
// Responde con los ejemplos de contratos/ con la fecha de hoy en Bogotá, para que lo hecho en esta visita se note.
import { http, HttpResponse } from "msw";
import dominio from "../../contratos/ejemplos/dominio_dimensiones.json";
import noAutenticado from "../../contratos/ejemplos/error.no_autenticado.json";
import sinPermiso from "../../contratos/ejemplos/error.sin_permiso.json";
import sesionHoy from "../../contratos/ejemplos/sesion_hoy.json";
import { fechaBogota } from "../src/sesion/hoy/hechosLocales";
import { rolDeTokenSimulado } from "../src/sesion/fuentes";

function negar(request: Request): Response | undefined {
  const rol = rolDeTokenSimulado((request.headers.get("Authorization") ?? "").replace(/^Bearer\s+/i, ""));
  if (!rol) return HttpResponse.json(noAutenticado, { status: 401 });
  if (rol !== "usuario") return HttpResponse.json(sinPermiso, { status: 403 });
  return undefined;
}

/**
 * Escenario de demostración: con `?sesion=completa` en la dirección de la página, la sesión de hoy llega ya hecha
 * (calentamiento, reto y bonus), para ver y fotografiar la pantalla Hoy del día terminado.
 */
function sesionDeHoy() {
  const fecha = fechaBogota();
  const pagina = typeof location === "undefined" ? "" : location.search;
  if (new URLSearchParams(pagina).get("sesion") !== "completa") return { ...sesionHoy, fecha };
  const momentos = sesionHoy.momentos.map((m) => ({ ...m, estado: "hecho" }));
  return { ...sesionHoy, fecha, momentos, hechos: momentos.length, completa: true };
}

export const manejadoresSesion = [
  http.get("*/v1/sesion/hoy", ({ request }) => negar(request) ?? HttpResponse.json(sesionDeHoy())),

  http.get("*/v1/yo/dominio", ({ request }) => negar(request) ?? HttpResponse.json(dominio)),

  // D17: la API registra de dónde vino la práctica. La sesión lo llama al empezar y no espera nada.
  http.post("*/v1/practica/inicio", ({ request }) => negar(request) ?? new HttpResponse(null, { status: 204 })),
];

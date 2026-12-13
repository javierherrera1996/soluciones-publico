// Servidor falso de los juegos con IA (agente S): conversación con el ciudadano simulado y Tradúcelo claro.
// Responde con los ejemplos de contratos/ejemplos/ y un guion fijo para el ciudadano. Solo el rol usuario.
import { http, HttpResponse } from "msw";
import inicioEjemplo from "../../contratos/ejemplos/conversacion_inicio.json";
import resultadoEjemplo from "../../contratos/ejemplos/conversacion_resultado.json";
import noAutenticado from "../../contratos/ejemplos/error.no_autenticado.json";
import sinPermiso from "../../contratos/ejemplos/error.sin_permiso.json";
import fraseEjemplo from "../../contratos/ejemplos/traducelo_frase.json";
import traduceloEjemplo from "../../contratos/ejemplos/traducelo_resultado.json";
import type { Animo, Momento, RespuestaTraducelo } from "../src/conversacion/tipos";
import { rolDeTokenSimulado } from "../src/sesion/fuentes";

const MAX_TURNOS = 6;

/** Lo que va diciendo el ciudadano falso, de molesto a contento. */
const GUION: { texto: string; animo: Animo }[] = [
  { texto: "Bueno, eso ya es algo. ¿Y si la tienda tampoco me responde, ustedes qué hacen?", animo: { valor: 50, nivel: "inquieto" } },
  { texto: "Listo, le mando la foto de la factura. ¿Hoy mismo me escribe?", animo: { valor: 75, nivel: "tranquilo" } },
  { texto: "Perfecto, así sí entiendo. Quedo pendiente de su mensaje.", animo: { valor: 75, nivel: "tranquilo" } },
  { texto: "Muchas gracias por explicarme con calma. Hasta luego.", animo: { valor: 95, nivel: "contento" } },
];

type Conversacion = { momento: Momento | null; turnos: number; animo: Animo };
let conversaciones = new Map<string, Conversacion>();

/** Vuelve al estado inicial (para las pruebas). */
export function reiniciarJuegosIA() {
  conversaciones = new Map();
}

const error = (codigo: string, mensaje: string, status: number, reintentable = false) =>
  HttpResponse.json({ error: { codigo, mensaje, reintentable } }, { status });

function negar(request: Request): Response | undefined {
  const rol = rolDeTokenSimulado((request.headers.get("Authorization") ?? "").replace(/^Bearer\s+/i, ""));
  if (!rol) return HttpResponse.json(noAutenticado, { status: 401 });
  if (rol !== "usuario") return HttpResponse.json(sinPermiso, { status: 403 });
  return undefined;
}

const leerMomento = (valor: unknown): Momento | null =>
  valor === "calentamiento" || valor === "reto" || valor === "bonus" ? valor : null;

export const manejadoresJuegosIA = [
  http.post("*/v1/conversaciones", ({ request }) => {
    const negado = negar(request);
    if (negado) return negado;
    const momento = leerMomento(new URL(request.url).searchParams.get("momento"));
    const id = crypto.randomUUID();
    conversaciones.set(id, { momento, turnos: 0, animo: inicioEjemplo.animo as Animo });
    return HttpResponse.json({ ...inicioEjemplo, id, momento }, { status: 201 });
  }),

  http.post("*/v1/conversaciones/:id/turnos", async ({ request, params }) => {
    const negado = negar(request);
    if (negado) return negado;
    const conv = conversaciones.get(String(params.id));
    if (!conv) return error("NO_ENCONTRADO", "No encontramos esa conversación.", 404);
    if (conv.turnos >= MAX_TURNOS) {
      return error("SESION_CERRADA", "Ya usaste los 6 turnos. Termina la conversación para ver tu resultado.", 409);
    }
    const { texto } = (await request.json()) as { texto: string };
    if (/@|\d{7,}/.test(texto)) {
      return error("VALIDACION", "Parece que tu mensaje trae un dato personal. Quítalo y vuelve a enviar.", 422);
    }
    const n = 1 + conv.turnos * 2;
    const linea = GUION[Math.min(conv.turnos, GUION.length - 1)];
    conv.turnos += 1;
    conv.animo = linea.animo;
    const restantes = MAX_TURNOS - conv.turnos;
    return HttpResponse.json({
      turno_servidor: { n, autor: "servidor", texto: texto.trim(), animo: null },
      turno_ciudadano: { n: n + 1, autor: "ciudadano", texto: linea.texto, animo: linea.animo },
      animo: linea.animo,
      fin: restantes === 0 || linea.animo.nivel === "contento",
      turnos_restantes: restantes,
    });
  }),

  http.post("*/v1/conversaciones/:id/calificar", ({ request, params }) => {
    const negado = negar(request);
    if (negado) return negado;
    const conv = conversaciones.get(String(params.id));
    if (!conv) return error("NO_ENCONTRADO", "No encontramos esa conversación.", 404);
    if (conv.turnos === 0) return error("VALIDACION", "Escríbele al menos un mensaje al ciudadano antes de terminar.", 422);
    return HttpResponse.json({ ...resultadoEjemplo, conversacion_id: params.id, momento: conv.momento, animo: conv.animo });
  }),

  http.get("*/v1/traducelo/siguiente", ({ request }) => {
    const negado = negar(request);
    if (negado) return negado;
    return HttpResponse.json({ ...fraseEjemplo, momento: leerMomento(new URL(request.url).searchParams.get("momento")) });
  }),

  http.post("*/v1/traducelo/:fraseId/respuesta", async ({ request, params }) => {
    const negado = negar(request);
    if (negado) return negado;
    if (params.fraseId !== fraseEjemplo.id) return error("NO_ENCONTRADO", "No encontramos esa frase.", 404);
    const cuerpo = (await request.json()) as RespuestaTraducelo;
    const fuera = typeof cuerpo.segundos === "number" && cuerpo.segundos > fraseEjemplo.tiempo_s + 5;
    return HttpResponse.json({
      ...traduceloEjemplo,
      momento: leerMomento(cuerpo.momento),
      fuera_de_tiempo: fuera,
      habilidades: fuera ? [] : traduceloEjemplo.habilidades,
    });
  }),
];

// Banco de preguntas falso (HAC-24): GET, POST y PATCH /v1/admin/preguntas con estado, como
// api/app/routers/preguntas_admin.py. Parte de los ejemplos de contratos/ejemplos/ y de tres preguntas inventadas
// (dicen «Dato de ejemplo»). Revisa la cita contra un documento de ejemplo, como api/app/preguntas/citas.py.
import { http, HttpResponse } from "msw";
import noAutenticado from "../../contratos/ejemplos/error.no_autenticado.json";
import imagenEjemplo from "../../contratos/ejemplos/imagen.json";
import sinPermiso from "../../contratos/ejemplos/error.sin_permiso.json";
import preguntaSemilla from "../../contratos/ejemplos/pregunta_admin.json";
import preguntaIa from "../../contratos/ejemplos/pregunta_admin.ia.json";
import type { CuerpoError } from "../src/lib/tipos";
import type {
  CambioPregunta,
  ConteoPreguntas,
  EstadoPregunta,
  Fuente,
  NuevaPregunta,
  PreguntaAdmin,
} from "../src/preguntas/tipos";
import { DIMENSION_DE_HABILIDAD } from "../src/preguntas/formato";
import { rolDeTokenSimulado } from "../src/sesion/fuentes";

// Mismos textos que la API.
export const SIN_CITA =
  "La cita no aparece tal cual en su documento, así que la pregunta no se puede aprobar. Corrige la cita o guárdala como borrador.";
const VF = "Una pregunta de verdadero o falso lleva dos opciones: «Verdadero» y «Falso».";
const OM = "Una pregunta de opción múltiple lleva 4 o 5 opciones.";
const CORRECTA = "La respuesta correcta tiene que ser una de las opciones.";

const DOCUMENTO_EJEMPLO = "4d5e6f70-8192-4a3b-9c4d-5e6f7a8b9c0d";

/** Documentos subidos que el banco falso conoce: el mismo de ejemplo que siembra api/scripts/cargar_preguntas.py. */
const DOCUMENTOS: Record<string, string> = {
  [DOCUMENTO_EJEMPLO]:
    "Dato de ejemplo. Esta circular es inventada.\n\nCircular de horarios de atención\n\n" +
    "1. Los puntos de atención abren de lunes a viernes de 7:00 a. m. a 4:30 p. m. en jornada continua.\n" +
    "2. Quien tome turno antes de la hora de cierre será atendido el mismo día.\n" +
    "3. Fuera de ese horario, las peticiones se pueden radicar por el canal virtual.\n",
};

/** Las diez habilidades y su dimensión: el grupo de una pregunta sale de su habilidad (migración 0009). */
const HABILIDADES = Object.keys(DIMENSION_DE_HABILIDAD);

const NOTA = "Dato de ejemplo: pregunta inventada para el modo de prueba.";

function inventadas(): PreguntaAdmin[] {
  const base = { dificultad_b: 0, documento_id: null, curso: null };
  return [
    {
      ...base,
      id: "ia-ejemplo-sin-cita",
      tipo: "opcion_multiple",
      enunciado: "Según la circular de ejemplo, ¿cuánto dura como máximo la espera en un punto de atención?",
      opciones: ["15 minutos", "30 minutos", "1 hora", "La circular no lo dice"],
      habilidad: "gestion_peticiones",
      correcta: 1,
      explicacion: "La circular dice que la espera no supera los 30 minutos.",
      fuentes: [
        {
          tipo: "documento",
          referencia: "Circular de horarios de atención (documento de ejemplo), punto 2",
          texto: "La espera en los puntos de atención no supera los 30 minutos.",
          documento_id: DOCUMENTO_EJEMPLO,
          nota: "Dato de ejemplo: esta cita no está en el documento. Sirve para mostrar una pregunta «sin cita».",
        },
      ],
      estado: "borrador",
      origen: "ia",
      grupo: "tecnica",
      documento_id: DOCUMENTO_EJEMPLO,
      cita_verificada: false,
      creada: "2026-12-12T14:10:00-05:00",
      actualizada: "2026-12-12T14:10:00-05:00",
    },
    {
      ...base,
      id: "manual-ejemplo-1",
      tipo: "opcion_multiple",
      enunciado: "Un ciudadano llega angustiado porque no entiende una respuesta. ¿Qué hace primero?",
      opciones: [
        "Le pide que vuelva a leerla con calma.",
        "Lo escucha y le pregunta qué parte no entiende.",
        "Le dice que la respuesta ya fue enviada.",
        "Le da el número de otra oficina.",
      ],
      habilidad: "empatia",
      correcta: 1,
      explicacion: "Escuchar primero y preguntar qué no entiende muestra interés y ayuda a resolver.",
      fuentes: [{ tipo: "otra", referencia: "Guía del equipo (dato de ejemplo)", nota: NOTA }],
      estado: "aprobada",
      origen: "manual",
      grupo: "socioemocional",
      cita_verificada: true,
      creada: "2026-12-11T09:00:00-05:00",
      actualizada: "2026-12-11T09:00:00-05:00",
    },
    {
      ...base,
      id: "manual-ejemplo-2",
      tipo: "verdadero_falso",
      enunciado: "Una respuesta clara usa siglas sin explicarlas, para ser breve.",
      opciones: ["Verdadero", "Falso"],
      habilidad: "lenguaje_claro",
      correcta: 1,
      explicacion: "Las siglas sin explicar confunden: se escriben completas la primera vez.",
      fuentes: [{ tipo: "otra", referencia: "Guía del equipo (dato de ejemplo)", nota: NOTA }],
      estado: "descartada",
      origen: "manual",
      grupo: "tecnica",
      cita_verificada: true,
      creada: "2026-12-10T11:00:00-05:00",
      actualizada: "2026-12-10T11:00:00-05:00",
    },
  ];
}

/** La semilla del contrato con una de las imágenes de web/public/preguntas (LEEME.md de esa carpeta). */
export const IMAGEN_SEMILLA = {
  url: "/preguntas/persona-alterada.webp",
  alt: "Un ciudadano molesto, de pie y con una carpeta en la mano, habla en la ventanilla; la servidora lo escucha tranquila, con las manos abiertas.",
  credito: imagenEjemplo.credito,
};

function inicial(): PreguntaAdmin[] {
  return structuredClone([{ ...preguntaSemilla, imagen: IMAGEN_SEMILLA }, preguntaIa, ...inventadas()]) as PreguntaAdmin[];
}

/** Estado del banco falso. Las pruebas llaman `reiniciar()` antes de cada una. */
export const bancoFalso = {
  preguntas: inicial(),
  /** URL de cada GET. */
  pedidos: [] as URL[],
  /** Cada PATCH: id y cuerpo. */
  cambios: [] as Array<{ id: string; cuerpo: CambioPregunta }>,
  /** Cada POST: el cuerpo. */
  creadas: [] as NuevaPregunta[],
  reiniciar() {
    this.preguntas = inicial();
    this.pedidos = [];
    this.cambios = [];
    this.creadas = [];
  },
};

// Citas: como api/app/preguntas/citas.py, en corto.
const normalizar = (texto: string) =>
  texto
    .normalize("NFC")
    .replace(/[‘’‚‛′]/g, "'")
    .replace(/[“”„«»″]/g, '"')
    .replace(/[‐‑‒–—−]/g, "-")
    .replace(/\s+/g, " ")
    .trim()
    .toLocaleLowerCase("es-CO");

function citaEnTexto(cita: string | null | undefined, texto: string | undefined): boolean {
  if (!cita || !texto) return false;
  const aguja = normalizar(cita).replace(/^[\s"'.,;:]+|[\s"'.,;:]+$/g, "");
  return aguja.length >= 12 && normalizar(texto).includes(aguja);
}

function citaVerificada(fuentes: Fuente[]): boolean {
  if (fuentes.length === 0) return false;
  return fuentes.every((f) => f.tipo !== "documento" || citaEnTexto(f.texto, DOCUMENTOS[f.documento_id ?? ""]));
}

const error = (codigo: CuerpoError["error"]["codigo"], mensaje: string, status: number) =>
  HttpResponse.json({ error: { codigo, mensaje, reintentable: false } } satisfies CuerpoError, { status });

const validacion = (mensaje: string) => error("VALIDACION", mensaje, 422);

/** 401 sin sesión, 403 si no es admin; undefined si puede seguir. */
function negar(request: Request): Response | undefined {
  const rol = rolDeTokenSimulado((request.headers.get("Authorization") ?? "").replace(/^Bearer\s+/i, ""));
  if (!rol) return HttpResponse.json(noAutenticado, { status: 401 });
  if (rol !== "admin") return HttpResponse.json(sinPermiso, { status: 403 });
  return undefined;
}

/** Las reglas que la API revisa con mensaje propio; null si la pregunta las cumple. */
function revisar(p: Pick<PreguntaAdmin, "tipo" | "opciones" | "correcta" | "fuentes" | "habilidad">): string | null {
  if (p.tipo === "verdadero_falso" && p.opciones.length !== 2) return VF;
  if (p.tipo === "opcion_multiple" && (p.opciones.length < 4 || p.opciones.length > 5)) return OM;
  if (!Number.isInteger(p.correcta) || p.correcta < 0 || p.correcta >= p.opciones.length) return CORRECTA;
  if (p.habilidad && !HABILIDADES.includes(p.habilidad)) return `No existe la habilidad «${p.habilidad}».`;
  if (!Array.isArray(p.fuentes) || p.fuentes.length === 0) return "Revisa el campo fuentes.";
  for (const f of p.fuentes) {
    if (!f.referencia?.trim()) return "Revisa el campo referencia.";
    if (f.tipo !== "otra" && !f.texto?.trim()) return "Revisa el campo fuentes.";
    if (f.tipo === "documento" && !f.documento_id) return "Revisa el campo fuentes.";
  }
  return null;
}

const ORDEN: Record<EstadoPregunta, number> = { borrador: 0, aprobada: 1, descartada: 2 };

function ordenar(preguntas: PreguntaAdmin[]): PreguntaAdmin[] {
  return [...preguntas].sort(
    (a, b) =>
      ORDEN[a.estado] - ORDEN[b.estado] ||
      Date.parse(b.actualizada) - Date.parse(a.actualizada) ||
      a.id.localeCompare(b.id),
  );
}

function contar(preguntas: PreguntaAdmin[]): ConteoPreguntas {
  const cuantas = (estado: EstadoPregunta) => preguntas.filter((p) => p.estado === estado).length;
  return { todas: preguntas.length, borrador: cuantas("borrador"), aprobada: cuantas("aprobada"), descartada: cuantas("descartada") };
}

const ESTADOS = ["borrador", "aprobada", "descartada"];
const ORIGENES = ["semilla", "manual", "ia"];

export const manejadoresPreguntas = [
  http.get("*/v1/admin/preguntas", ({ request }) => {
    const negado = negar(request);
    if (negado) return negado;
    const url = new URL(request.url);
    bancoFalso.pedidos.push(url);
    const estado = url.searchParams.get("estado");
    const origen = url.searchParams.get("origen");
    if ((estado !== null && !ESTADOS.includes(estado)) || (origen !== null && !ORIGENES.includes(origen))) {
      return validacion("Revisa el campo estado u origen.");
    }
    const q = (url.searchParams.get("q") ?? "").trim().toLocaleLowerCase("es-CO");
    const preguntas = bancoFalso.preguntas.filter(
      (p) =>
        (!estado || p.estado === estado) &&
        (!origen || p.origen === origen) &&
        (!q ||
          [p.enunciado, p.explicacion, p.id, p.curso ?? "", p.habilidad ?? ""].some((t) => t.toLocaleLowerCase("es-CO").includes(q))),
    );
    return HttpResponse.json({ preguntas: ordenar(preguntas), conteo: contar(bancoFalso.preguntas) });
  }),

  http.post("*/v1/admin/preguntas", async ({ request }) => {
    const negado = negar(request);
    if (negado) return negado;
    const nueva = (await request.json()) as NuevaPregunta;
    bancoFalso.creadas.push(nueva);
    // Como la API: la habilidad es obligatoria al crear y el grupo sale de ella.
    if (!nueva.habilidad) return validacion("Revisa el campo habilidad.");
    const problema = revisar({ ...nueva, habilidad: nueva.habilidad });
    if (problema) return validacion(problema);
    const cita = citaVerificada(nueva.fuentes);
    const estado = nueva.estado ?? "aprobada";
    if (estado === "aprobada" && !cita) return validacion(SIN_CITA);
    const ahora = new Date().toISOString();
    const creada: PreguntaAdmin = {
      id: `manual-${Math.random().toString(16).slice(2, 14).padEnd(12, "0")}`,
      tipo: nueva.tipo,
      enunciado: nueva.enunciado,
      opciones: nueva.opciones,
      habilidad: nueva.habilidad ?? null,
      curso: nueva.curso ?? null,
      imagen: nueva.imagen ?? null,
      correcta: nueva.correcta,
      explicacion: nueva.explicacion,
      fuentes: nueva.fuentes,
      estado,
      origen: "manual",
      grupo: DIMENSION_DE_HABILIDAD[nueva.habilidad] ?? nueva.grupo,
      documento_id: null,
      cita_verificada: cita,
      creada: ahora,
      actualizada: ahora,
      dificultad_b: nueva.dificultad_b ?? 0,
    };
    bancoFalso.preguntas.push(creada);
    return HttpResponse.json(creada, { status: 201 });
  }),

  http.patch("*/v1/admin/preguntas/:id", async ({ request, params }) => {
    const negado = negar(request);
    if (negado) return negado;
    const id = String(params.id);
    const cuerpo = (await request.json()) as CambioPregunta;
    bancoFalso.cambios.push({ id, cuerpo });
    if (Object.keys(cuerpo).length === 0) return validacion("Revisa los datos enviados.");
    const indice = bancoFalso.preguntas.findIndex((p) => p.id === id);
    if (indice < 0) return error("NO_ENCONTRADO", "No encontramos esa pregunta.", 404);
    const antes = bancoFalso.preguntas[indice];
    const despues: PreguntaAdmin = { ...antes, ...cuerpo } as PreguntaAdmin;
    const problema = revisar(despues);
    if (problema) return validacion(problema);
    if (despues.estado === "aprobada" && !despues.habilidad) {
      return validacion("Elige la habilidad que entrena la pregunta antes de aprobarla.");
    }
    if (despues.habilidad && DIMENSION_DE_HABILIDAD[despues.habilidad]) despues.grupo = DIMENSION_DE_HABILIDAD[despues.habilidad];
    despues.cita_verificada = citaVerificada(despues.fuentes);
    if (despues.estado === "aprobada" && !despues.cita_verificada) return validacion(SIN_CITA);
    despues.actualizada = new Date().toISOString();
    bancoFalso.preguntas[indice] = despues;
    return HttpResponse.json(despues);
  }),
];

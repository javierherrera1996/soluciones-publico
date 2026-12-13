// Servidor falso de A4 · Documentos (HAC-27, SPEC §5.1): parte de los ejemplos de contratos/ejemplos/ y guarda
// en memoria lo que se sube y lo que se genera, para probar la pantalla en modo mocks. No llama a ninguna IA.
import { delay, http, HttpResponse } from "msw";
import listaDocumentos from "../../contratos/ejemplos/lista_documentos.json";
import noAutenticado from "../../contratos/ejemplos/error.no_autenticado.json";
import sinPermiso from "../../contratos/ejemplos/error.sin_permiso.json";
import type { Documento, NuevoDocumento } from "../src/documentos/tipos";
import type { CuerpoError } from "../src/lib/tipos";
import { rolDeTokenSimulado } from "../src/sesion/fuentes";

/** Cuántas preguntas «propone» cada generación, como CREADOR_PREGUNTAS_POR_LLAMADA en la API. */
export const PREGUNTAS_POR_LLAMADA = 5;

/** Cuánto tarda la generación falsa en el navegador (la real, unos 30 s). En las pruebas, nada. */
const ESPERA_GENERAR_MS = import.meta.env.MODE === "test" ? 0 : 2500;

let documentos: Documento[] = [];

/** Vuelve a los documentos del ejemplo del contrato. */
export function reiniciarDocumentos(): void {
  documentos = structuredClone(listaDocumentos.documentos) as Documento[];
}
reiniciarDocumentos();

function error(codigo: CuerpoError["error"]["codigo"], mensaje: string, estado: number) {
  return HttpResponse.json({ error: { codigo, mensaje, reintentable: false } } satisfies CuerpoError, { status: estado });
}

/** 401 sin sesión y 403 si no es admin; undefined si puede seguir. */
function soloAdmin(request: Request): Response | undefined {
  const rol = rolDeTokenSimulado((request.headers.get("Authorization") ?? "").replace(/^Bearer\s+/i, ""));
  if (!rol) return HttpResponse.json(noAutenticado, { status: 401 });
  if (rol !== "admin") return HttpResponse.json(sinPermiso, { status: 403 });
  return undefined;
}

// Una versión corta de api/app/agentes/datos_personales.py, para ver el rechazo en modo mocks.
const DATOS_PERSONALES: Array<[RegExp, string]> = [
  [/[\w.+-]+@[\w-]+(?:\.[\w-]+)+/, "un correo"],
  [/(?<![\w.,])(?:\+?57[\s.-]?)?\(?(?:3\d{2}|60\d)\)?[\s.-]?\d{3}[\s.-]?\d{4}(?!\d)/, "un teléfono"],
  [/(?:c[ée]dula|\bc\.\s?c\.?)[^\d\n]{0,15}\d[\d.\s]{4,14}\d/i, "un número de cédula"],
];

function datoPersonal(texto: string): string | null {
  return DATOS_PERSONALES.find(([patron]) => patron.test(texto))?.[1] ?? null;
}

export const manejadoresDocumentos = [
  http.get("*/v1/admin/documentos", ({ request }) => soloAdmin(request) ?? HttpResponse.json({ documentos })),

  http.post("*/v1/admin/documentos", async ({ request }) => {
    const negado = soloAdmin(request);
    if (negado) return negado;
    const cuerpo = (await request.json().catch(() => null)) as Partial<NuevoDocumento> | null;
    const titulo = typeof cuerpo?.titulo === "string" ? cuerpo.titulo.trim() : "";
    const texto = typeof cuerpo?.texto === "string" ? cuerpo.texto.trim() : "";
    if (!titulo || titulo.length > 200) return error("VALIDACION", "Revisa el campo titulo.", 422);
    if (!texto || texto.length > 200_000) return error("VALIDACION", "Revisa el campo texto.", 422);
    const clase = datoPersonal(`${titulo}\n${texto}`);
    if (clase) {
      return error(
        "VALIDACION",
        `Parece que el texto trae ${clase}. No subas documentos con datos personales: quítalo y vuelve a intentarlo.`,
        422,
      );
    }
    const documento: Documento = {
      id: crypto.randomUUID(),
      titulo,
      estado: "listo",
      creado: new Date().toISOString(),
      preguntas_generadas: 0,
      error: null,
    };
    documentos = [documento, ...documentos];
    return HttpResponse.json(documento, { status: 201 });
  }),

  http.post("*/v1/admin/documentos/:id/generar", async ({ request, params }) => {
    const negado = soloAdmin(request);
    if (negado) return negado;
    const actual = documentos.find((d) => d.id === params.id);
    if (!actual) return error("NO_ENCONTRADO", "No encontramos ese documento.", 404);
    await delay(ESPERA_GENERAR_MS);
    const listo: Documento = {
      ...actual,
      estado: "listo",
      error: null,
      preguntas_generadas: actual.preguntas_generadas + PREGUNTAS_POR_LLAMADA,
    };
    documentos = documentos.map((d) => (d.id === listo.id ? listo : d));
    return HttpResponse.json(listo);
  }),
];

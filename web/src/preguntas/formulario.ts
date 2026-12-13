// Estado del formulario de crear y editar una pregunta: valores, revisión antes de mandar y lo que va a la API.
// Las reglas son las del contrato (nueva_pregunta, cambio_pregunta y fuente); la API las vuelve a revisar.
import { grupoDe } from "./formato";
import type { CambioPregunta, EstadoPregunta, Fuente, GrupoHabilidad, NuevaPregunta, PreguntaAdmin, TipoFuente, TipoPregunta } from "./tipos";

export const LIMITES = { enunciado: 1000, opcion: 300, explicacion: 2000, referencia: 500, texto: 2000, curso: 80 } as const;
export const MAX_OPCIONES = 5;
export const MAX_FUENTES = 10;
export const VERDADERO_FALSO = ["Verdadero", "Falso"] as const;

const PATRON_CURSO = /^[a-z0-9]+(-[a-z0-9]+)*$/;
const PATRON_UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** Una fuente en el formulario. `original` guarda los campos que no se editan aquí (capítulo, página, url…). */
export type FuenteFormulario = {
  clave: number;
  original: Fuente | null;
  tipo: TipoFuente;
  referencia: string;
  texto: string;
  documento_id: string;
};

export type ValoresPregunta = {
  tipo: TipoPregunta;
  enunciado: string;
  opciones: string[];
  correcta: number;
  explicacion: string;
  grupo: GrupoHabilidad;
  /** "" = sin habilidad. */
  habilidad: string;
  /** "" = sin curso. */
  curso: string;
  fuentes: FuenteFormulario[];
  /** Solo al crear: «aprobada» llega a los usuarios de una vez (si la cita está verificada). */
  estado: Extract<EstadoPregunta, "borrador" | "aprobada">;
};

let siguienteClave = 1;
const clave = () => siguienteClave++;

export function fuenteVacia(tipo: TipoFuente = "manual"): FuenteFormulario {
  return { clave: clave(), original: null, tipo, referencia: "", texto: "", documento_id: "" };
}

export function valoresVacios(): ValoresPregunta {
  return {
    tipo: "opcion_multiple",
    enunciado: "",
    opciones: ["", "", "", ""],
    correcta: 0,
    explicacion: "",
    grupo: "socioemocional",
    habilidad: "",
    curso: "",
    fuentes: [fuenteVacia()],
    estado: "aprobada",
  };
}

export function valoresDe(pregunta: PreguntaAdmin): ValoresPregunta {
  return {
    tipo: pregunta.tipo,
    enunciado: pregunta.enunciado,
    opciones: [...pregunta.opciones],
    correcta: pregunta.correcta,
    explicacion: pregunta.explicacion,
    grupo: pregunta.grupo,
    habilidad: pregunta.habilidad ?? "",
    curso: pregunta.curso ?? "",
    fuentes: pregunta.fuentes.map((f) => ({
      clave: clave(),
      original: f,
      tipo: f.tipo,
      referencia: f.referencia,
      texto: f.texto ?? "",
      documento_id: f.documento_id ?? "",
    })),
    estado: pregunta.estado === "borrador" ? "borrador" : "aprobada",
  };
}

/** Al cambiar el tipo: verdadero o falso lleva «Verdadero» y «Falso»; opción múltiple, 4 opciones para llenar. */
export function conTipo(valores: ValoresPregunta, tipo: TipoPregunta): ValoresPregunta {
  if (tipo === valores.tipo) return valores;
  const opciones = tipo === "verdadero_falso" ? [...VERDADERO_FALSO] : ["", "", "", ""];
  return { ...valores, tipo, opciones, correcta: 0 };
}

/** La fuente como la pide el contrato: sin campos vacíos y con `documento_id` solo si es de un documento. */
export function fuenteParaApi(f: FuenteFormulario): Fuente {
  const { tipo: _t, referencia: _r, texto: _x, documento_id: _d, ...resto } = f.original ?? ({} as Partial<Fuente>);
  const fuente: Fuente = { tipo: f.tipo, referencia: f.referencia.trim() };
  const texto = f.texto.trim();
  if (texto) fuente.texto = texto;
  if (f.tipo === "documento") fuente.documento_id = f.documento_id.trim().toLowerCase();
  for (const [campo, valor] of Object.entries(resto)) {
    if (valor !== null && valor !== undefined) (fuente as Record<string, unknown>)[campo] = valor;
  }
  return fuente;
}

export type Errores = Partial<Record<string, string>>;

/**
 * Qué falta o sobra antes de mandar. Las claves son los ids de los campos del formulario. La habilidad se pide al
 * crear y en toda pregunta aprobada (la API y la migración 0009 lo exigen); un borrador de la IA puede seguir sin ella.
 */
export function revisar(valores: ValoresPregunta, creando = false): Errores {
  const errores: Errores = {};
  if (!valores.enunciado.trim()) errores.enunciado = "Escribe la pregunta.";
  if (!valores.habilidad && (creando || valores.estado === "aprobada")) {
    errores.habilidad = "Elige la habilidad que entrena la pregunta.";
  }
  if (valores.tipo === "opcion_multiple") {
    valores.opciones.forEach((opcion, i) => {
      if (!opcion.trim()) errores[`opcion-${i}`] = "Escribe esta opción o quítala.";
    });
    const repetidas = valores.opciones.map((o) => o.trim().toLocaleLowerCase("es-CO")).filter(Boolean);
    if (new Set(repetidas).size < repetidas.length) errores.opciones = "Hay dos opciones iguales.";
  }
  if (valores.correcta < 0 || valores.correcta >= valores.opciones.length) errores.correcta = "Marca la respuesta correcta.";
  if (!valores.explicacion.trim()) errores.explicacion = "Explica por qué la correcta es la correcta.";
  const curso = valores.curso.trim();
  if (curso && !PATRON_CURSO.test(curso)) errores.curso = "Usa minúsculas, números y guiones, como «curso-alterado».";
  if (valores.fuentes.length === 0) errores.fuentes = "Una pregunta sin fuente no entra: agrega al menos una.";
  valores.fuentes.forEach((f, i) => {
    if (!f.referencia.trim()) errores[`fuente-${i}-referencia`] = "Di de dónde sale, p. ej. «Manual V3, capítulo III, página 60».";
    if (f.tipo !== "otra" && !f.texto.trim()) errores[`fuente-${i}-texto`] = "Copia la cita tal cual aparece.";
    if (f.tipo === "documento" && !PATRON_UUID.test(f.documento_id.trim())) {
      errores[`fuente-${i}-documento`] = "Pega el id del documento (36 caracteres, con guiones).";
    }
  });
  return errores;
}

/** Cuerpo de POST /v1/admin/preguntas. */
export function nuevaPregunta(valores: ValoresPregunta): NuevaPregunta {
  return {
    tipo: valores.tipo,
    enunciado: valores.enunciado.trim(),
    opciones: valores.opciones.map((o) => o.trim()),
    correcta: valores.correcta,
    explicacion: valores.explicacion.trim(),
    fuentes: valores.fuentes.map(fuenteParaApi),
    // El grupo sale de la habilidad (migración 0009); sin habilidad, se queda el que tenía.
    grupo: grupoDe(valores.habilidad) ?? valores.grupo,
    habilidad: valores.habilidad || null,
    curso: valores.curso.trim() || null,
    estado: valores.estado,
  };
}

/** JSON con las llaves en orden: dos fuentes con los mismos campos en otro orden son la misma fuente. */
function canonico(valor: unknown): string {
  return JSON.stringify(valor ?? null, (_llave, v: unknown) =>
    v && typeof v === "object" && !Array.isArray(v)
      ? Object.fromEntries(Object.entries(v as Record<string, unknown>).sort(([a], [b]) => a.localeCompare(b)))
      : v,
  );
}

/** Cuerpo de PATCH /v1/admin/preguntas/{id}: solo lo que cambió. null si no cambió nada. */
export function cambioDe(pregunta: PreguntaAdmin, valores: ValoresPregunta): CambioPregunta | null {
  const { estado: _estado, ...nueva } = nuevaPregunta(valores);
  const cambio: Record<string, unknown> = {};
  for (const [campo, valor] of Object.entries(nueva)) {
    const antes = (pregunta as unknown as Record<string, unknown>)[campo];
    if (canonico(valor) !== canonico(antes)) cambio[campo] = valor;
  }
  // Si cambian las opciones, la API revisa la correcta con ellas: va siempre con su tipo y su correcta.
  if ("opciones" in cambio || "tipo" in cambio) Object.assign(cambio, { tipo: nueva.tipo, opciones: nueva.opciones, correcta: nueva.correcta });
  return Object.keys(cambio).length > 0 ? (cambio as CambioPregunta) : null;
}

// Tipos escritos a mano, iguales a contratos/schemas/. Si un schema cambia, cambia aquí en el mismo PR.

export type TipoPregunta = "opcion_multiple" | "verdadero_falso";
export type EstadoPregunta = "borrador" | "aprobada" | "descartada";
export type OrigenPregunta = "semilla" | "manual" | "ia";
export type GrupoHabilidad = "tecnica" | "socioemocional" | "estrategica";
export type TipoFuente = "manual" | "documento" | "otra";

/** fuente.schema.json: la cita que respalda una pregunta. En manual y documento, `texto` es obligatorio. */
export type Fuente = {
  tipo: TipoFuente;
  referencia: string;
  texto?: string | null;
  capitulo?: string | null;
  pagina?: number | null;
  pagina_pdf?: number | null;
  entrada?: string | null;
  cita?: number | null;
  documento_id?: string | null;
  url?: string | null;
  nota?: string | null;
  detalle?: Record<string, unknown> | null;
};

/** imagen.schema.json: escena opcional del enunciado. `url` es /preguntas/archivo.webp (web/public) o https. */
export type Imagen = { url: string; alt: string; credito?: string | null };

/** pregunta_admin.schema.json: la pregunta completa, con la correcta, las fuentes y la revisión. */
export type PreguntaAdmin = {
  id: string;
  tipo: TipoPregunta;
  enunciado: string;
  opciones: string[];
  /** Id en la tabla habilidades, o null. */
  habilidad: string | null;
  curso: string | null;
  /** Opcional (migración 0006). */
  imagen?: Imagen | null;
  /** Índice de la opción correcta, desde 0. */
  correcta: number;
  explicacion: string;
  fuentes: Fuente[];
  estado: EstadoPregunta;
  origen: OrigenPregunta;
  grupo: GrupoHabilidad;
  documento_id: string | null;
  /** La calcula la API. En false, la pregunta queda «sin cita» y no se puede aprobar. */
  cita_verificada: boolean;
  creada: string;
  actualizada: string;
  dificultad_b: number;
};

/** Cuántas hay en total y por estado. La API cuenta todas, sin aplicar los filtros. */
export type ConteoPreguntas = { todas: number; borrador: number; aprobada: number; descartada: number };

/** lista_preguntas_admin.schema.json: GET /v1/admin/preguntas?estado=&origen=&q= */
export type ListaPreguntasAdmin = { preguntas: PreguntaAdmin[]; conteo: ConteoPreguntas };

/** nueva_pregunta.schema.json: POST /v1/admin/preguntas. Sin `estado`, nace aprobada. */
export type NuevaPregunta = {
  tipo: TipoPregunta;
  enunciado: string;
  opciones: string[];
  correcta: number;
  explicacion: string;
  fuentes: Fuente[];
  /** Sale de la habilidad (migración 0009): la API lo calcula aunque llegue otro. */
  grupo: GrupoHabilidad;
  /** Obligatoria al crear (nueva_pregunta.schema.json); null solo en un PATCH de un borrador. */
  habilidad?: string | null;
  curso?: string | null;
  imagen?: Imagen | null;
  dificultad_b?: number;
  estado?: "borrador" | "aprobada";
};

/** cambio_pregunta.schema.json: PATCH /v1/admin/preguntas/{id}. Al menos un campo; aprobar es { estado: "aprobada" }. */
export type CambioPregunta = Partial<Omit<NuevaPregunta, "estado">> & { estado?: EstadoPregunta };

/** Filtros de la lista: null = todos; q es el texto del buscador. */
export type FiltroPreguntas = { estado: EstadoPregunta | null; origen: OrigenPregunta | null; q: string };

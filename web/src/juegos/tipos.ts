// Tipos de los juegos rápidos, iguales a contratos/schemas/juego_*.schema.json, pregunta y resultado_pregunta.
// Si un schema cambia, cambia aquí en el mismo PR.
import type { Fuente, Imagen } from "../preguntas/tipos";

export type { Fuente, Imagen };

/** Momento de la sesión diaria desde el que se abrió el juego (query param `momento`). */
export type Momento = "calentamiento" | "reto" | "bonus";

/** Juegos con contenido propio (GET /v1/juegos/{juego}/siguiente). */
export type JuegoConContenido = "que_le_falto" | "termometro" | "la_fila";

export type Canal = "ventanilla" | "telefono" | "digital";

/** juego_avance.schema.json: cómo le fue en cada habilidad en este juego. */
export type AvanceHabilidad = {
  id: string;
  aciertos: number;
  total: number;
  p_dominio_antes?: number | null;
  p_dominio_despues?: number | null;
};

/** Campos que comparten los tres resultados (juego_<juego>_resultado). */
export type ResultadoBase = {
  juego: JuegoConContenido;
  item_id: string;
  momento: Momento | null;
  aciertos: number;
  total: number;
  habilidades: AvanceHabilidad[];
  /** true si ya lo había jugado esta semana: no suma de nuevo. */
  repetido: boolean;
};

// ¿Qué le faltó? -------------------------------------------------------------------------------

export type JuegoQueLeFalto = {
  juego: "que_le_falto";
  id: string;
  titulo: string;
  canal: Canal;
  habilidades: string[];
  enunciado: string;
  respuesta_colega: string;
  opciones: Array<{ id: string; texto: string }>;
  ficticio: true;
};

export type RespuestaQueLeFalto = { marcadas: string[]; momento?: Momento | null };

export type OpcionCalificadaQueLeFalto = {
  id: string;
  texto: string;
  falta: boolean;
  marcada: boolean;
  acierto: boolean;
  habilidad: string;
};

export type ResultadoQueLeFalto = ResultadoBase & {
  juego: "que_le_falto";
  perfecto: boolean;
  opciones: OpcionCalificadaQueLeFalto[];
  explicacion: string;
  respuesta_mejorada: string;
  fuentes: Fuente[];
};

// Termómetro -----------------------------------------------------------------------------------

export type OpcionTermometro = { id: string; texto: string; efecto: number; va_a: string };

export type NodoTermometro = { id: string; ciudadano: string; fin: boolean; opciones: OpcionTermometro[] };

export type JuegoTermometro = {
  juego: "termometro";
  id: string;
  titulo: string;
  canal: Canal;
  perfil: { animo: string; prisa?: string; conocimiento_tramite?: string };
  habilidades: string[];
  animo_inicial: number;
  meta: number;
  inicio: string;
  nodos: NodoTermometro[];
  ficticio: true;
};

export type RespuestaTermometro = { elegidas: string[]; momento?: Momento | null };

export type PasoRecorrido = {
  nodo: string;
  ciudadano: string;
  elegida: { id: string; texto: string; efecto: number };
  animo: number;
  acierto: boolean;
  habilidad: string;
  retro: string;
  fuente: Fuente | null;
  mejor: { texto: string; retro: string } | null;
};

export type ResultadoTermometro = ResultadoBase & {
  juego: "termometro";
  animo_inicial: number;
  animo_final: number;
  meta: number;
  gano: boolean;
  final: string;
  recorrido: PasoRecorrido[];
};

// La fila --------------------------------------------------------------------------------------

export type PersonaFila = { id: string; emoji: string; descripcion: string; dice: string | null; llegada: number };

export type JuegoLaFila = {
  juego: "la_fila";
  id: string;
  titulo: string;
  contexto: string;
  habilidades: string[];
  personas: PersonaFila[];
  ficticio: true;
};

export type RespuestaLaFila = { orden: string[]; momento?: Momento | null };

export type PersonaCalificadaFila = PersonaFila & {
  prioritaria: boolean;
  posicion: number;
  acierto: boolean;
  motivo: string;
  fuente: Fuente | null;
  habilidad: string;
};

export type ResultadoLaFila = ResultadoBase & {
  juego: "la_fila";
  orden_correcto: string[];
  personas: PersonaCalificadaFila[];
  regla: string;
  fuentes: Fuente[];
};

// Pregunta del Manual --------------------------------------------------------------------------

/** pregunta.schema.json: GET /v1/preguntas/siguiente, sin la correcta. */
export type Pregunta = {
  id: string;
  tipo: "opcion_multiple" | "verdadero_falso";
  enunciado: string;
  imagen?: Imagen | null;
  opciones: string[];
  habilidad?: string | null;
  curso?: string | null;
};

/** resultado_pregunta.schema.json: POST /v1/preguntas/{id}/respuesta. */
export type ResultadoPregunta = {
  correcta: boolean;
  indice_correcto: number;
  explicacion: string;
  fuentes: Fuente[];
};

/** juego_leccion.schema.json: POST /v1/juegos/pregunta_manual/leccion. */
export type Leccion = { preguntas: string[]; momento?: Momento | null };

/** juego_leccion_resultado.schema.json */
export type ResultadoLeccion = {
  juego: "pregunta_manual";
  momento: Momento | null;
  aciertos: number;
  total: number;
  habilidades: AvanceHabilidad[];
};

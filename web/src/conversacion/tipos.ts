// Tipos de los juegos con IA, iguales a contratos/schemas/conversacion_*.schema.json y traducelo_*.schema.json.

export type Momento = "calentamiento" | "reto" | "bonus";
export const MOMENTOS: readonly Momento[] = ["calentamiento", "reto", "bonus"];

export type NivelAnimo = "furioso" | "molesto" | "inquieto" | "tranquilo" | "contento";

/** conversacion_animo: 0 es furioso y 100 contento. */
export type Animo = { valor: number; nivel: NivelAnimo };

/** conversacion_turno */
export type Turno = { n: number; autor: "ciudadano" | "servidor"; texto: string; animo?: Animo | null };

/** conversacion_inicio */
export type ConversacionInicio = {
  id: string;
  caso: { id: string; titulo: string; canal: "ventanilla" | "telefono" | "digital"; habilidades: string[] };
  momento: Momento | null;
  turnos: Turno[];
  animo: Animo;
  max_turnos: number;
  turnos_restantes: number;
  estado: "abierta" | "calificada";
};

/** conversacion_respuesta */
export type ConversacionRespuesta = {
  turno_servidor: Turno;
  turno_ciudadano: Turno;
  animo: Animo;
  fin: boolean;
  turnos_restantes: number;
};

/** fuente.schema.json (lo que se muestra de una cita). */
export type Fuente = {
  tipo: "manual" | "documento" | "otra";
  referencia: string;
  texto?: string | null;
  capitulo?: string | null;
  pagina?: number | null;
};

/** conversacion_criterio */
export type CriterioCalificado = {
  id: string;
  nombre: string;
  puntaje: number;
  lecturas: number[];
  incierto: boolean;
  evidencia: string;
  retroalimentacion: string;
  cita: Fuente | null;
};

export type CambioHabilidad = { id: string; antes: number; despues: number };

/** Lo que comparten conversacion_resultado y traducelo_resultado. */
export type Calificacion = {
  criterios: CriterioCalificado[];
  comentario: string;
  intento_manipulacion: boolean;
  aciertos: number;
  total: number;
  habilidades: CambioHabilidad[];
};

/** conversacion_resultado */
export type ConversacionResultado = Calificacion & { conversacion_id: string; momento: Momento | null; animo: Animo };

export type ProblemaFrase =
  | "jerga"
  | "siglas"
  | "frase_larga"
  | "voz_pasiva"
  | "sin_paso_siguiente"
  | "lenguaje_no_incluyente"
  | "tono_distante";

/** traducelo_frase */
export type FraseTraducelo = {
  id: string;
  titulo: string;
  contexto: string;
  frase_funcionario: string;
  tiempo_s: number;
  habilidades: string[];
  momento: Momento | null;
};

/** traducelo_respuesta */
export type RespuestaTraducelo = { texto: string; segundos?: number | null; momento?: Momento | null };

/** traducelo_resultado */
export type TraduceloResultado = Calificacion & {
  frase_id: string;
  momento: Momento | null;
  fuera_de_tiempo: boolean;
  version_clara: string;
  datos_obligatorios: string[];
  problemas: ProblemaFrase[];
  fuentes: Fuente[];
};

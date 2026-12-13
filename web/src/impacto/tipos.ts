// Formato `impacto_panel` (contratos/schemas/impacto_*.schema.json): GET /v1/admin/impacto.

export type Fuente = "todos" | "sinteticos" | "reales";
export type Ronda = "base" | "semana4" | "semana8";
export type RondaSeguimiento = Exclude<Ronda, "base">;

/** Lo que trae cada bloque de valores (promedios del grupo). */
export type Medida =
  | "prosocialidad"
  | "confianza"
  | "confiabilidad"
  | "generosidad"
  | "confianza_neta"
  | "equidad"
  | "minimo_aceptable"
  | "cooperacion"
  | "dominio"
  | "practica";

export type Valores = Record<Medida, number | null>;

/** Un grupo en una ronda. Con menos de 10 personas: pequeno, sin n ni valores. */
export type Bloque = { n: number; pequeno: false; valores: Valores } | { n: null; pequeno: true; valores: null };

export type BloqueRonda = Bloque & { ronda: Ronda };

export type GrupoIndices = { id: string; nombre: string; rondas: BloqueRonda[] };

export type ComparacionRonda = { ronda: Ronda; z1: Bloque; z0: Bloque };

export type JuegoConfianza = "dictador" | "ultimatum" | "confianza" | "bienes_publicos";
export type CampoDecision = "da" | "oferta" | "minimo_aceptable" | "envia" | "aporta";

export type Distribucion = {
  juego: JuegoConfianza;
  campo: CampoDecision;
  ronda: Ronda;
  n: number | null;
  pequeno: boolean;
  conteos: number[] | null;
};

export type Coeficiente = { valor: number; ee: number; ic_bajo: number; ic_alto: number };

export type Resultado = "prosocialidad" | "confianza_neta" | "confiabilidad" | "generosidad" | "dominio";

export type EstimacionLista = {
  resultado: Resultado;
  ronda: RondaSeguimiento;
  estado: "listo";
  n: number;
  n_z1: number;
  n_z0: number;
  promedio_base: number;
  promedio_ronda: number;
  desviacion: number;
  diferencia_practica: number;
  /** El resultado principal: efecto de recibir la invitación. */
  itt: Coeficiente;
  /** Secundario: 2SLS, el efecto por práctica en quienes practican más por la invitación (LATE). */
  efecto: Coeficiente;
  primera_etapa: Coeficiente;
  f_primera_etapa: number;
  f_robusta: number;
  mco: Coeficiente;
  /** Solo en la simulación: el efecto del proceso generador. */
  verdadero: { efecto: number; itt: number } | null;
};

export type EstimacionInsuficiente = {
  resultado: Resultado;
  ronda: RondaSeguimiento;
  estado: "insuficiente";
  motivo: string;
  n: number | null;
};

export type Estimacion = EstimacionLista | EstimacionInsuficiente;

export type VariableGemelo =
  | "dominio_tecnica"
  | "dominio_socioemocional"
  | "dominio_estrategica"
  | "confianza"
  | "confiabilidad"
  | "generosidad"
  | "equidad"
  | "cooperacion"
  | "practica_semanal";

export type GrupoGemelo = {
  grupo: string;
  n: number | null;
  pequeno: boolean;
  gemelo: string | null;
  similitud: number | null;
  parecidos: VariableGemelo[];
  diferencias: Array<{ variable: VariableGemelo; direccion: "mas" | "menos" }>;
};

export type FilaPoder = { n: number; mde_itt: number; mde_late: number | null };

export type ResultadoPoder = {
  resultado: Resultado;
  r2_base: number;
  proporcion_invitados: number;
  diferencia_practica: number;
  desviacion: number;
  filas: FilaPoder[];
};

export type Poder =
  | { estado: "listo"; ronda: "semana8"; alfa: number; potencia: number; resultados: ResultadoPoder[] }
  | { estado: "insuficiente"; motivo: string };

export type BrazoAtricion =
  | { base: number; con_ronda: number; atricion: number; pequeno: false }
  | { base: null; con_ronda: null; atricion: null; pequeno: true };

export type Atricion = { ronda: RondaSeguimiento; z1: BrazoAtricion; z0: BrazoAtricion };

export type PanelImpacto = {
  generado: string;
  fuente: Fuente;
  datos_sinteticos: boolean;
  /** Todos los jugadores son sintéticos: es una simulación del diseño, no evidencia de impacto. */
  simulacion: boolean;
  aviso: string | null;
  minimo_grupo: number;
  personas: { total: number; sinteticas: number; reales: number };
  indices: GrupoIndices[];
  comparacion: ComparacionRonda[];
  distribucion: Distribucion[];
  estimaciones: Estimacion[];
  poder: Poder;
  atricion: Atricion[];
  gemelos: { por_entidad: GrupoGemelo[]; por_canal: GrupoGemelo[] };
};

// Tipos escritos a mano, iguales a contratos/schemas/confianza_*. Si un schema cambia, cambia aquí en el mismo PR.

export type Ronda = "base" | "semana4" | "semana8";
export type JuegoConfianza = "dictador" | "ultimatum" | "confianza" | "bienes_publicos";
export type Contraparte = "colega" | "sintetico" | "mixto";
export type EstadoRonda = "abierta" | "completa" | "proxima" | "cerrada";

/** confianza_decision.schema.json: la forma de `decision` según el juego (SPEC §4). */
export type DecisionDictador = { da: number };
export type DecisionUltimatum = { oferta: number; minimo_aceptable: number };
/** devuelve: "3", "6", …, "30" → cuánto devolvería si le llegan esas fichas. */
export type DecisionConfianza = { envia: number; devuelve: Record<string, number> };
export type DecisionBienes = { aporta: number };

export type DecisionPorJuego = {
  dictador: DecisionDictador;
  ultimatum: DecisionUltimatum;
  confianza: DecisionConfianza;
  bienes_publicos: DecisionBienes;
};
export type Decision = DecisionPorJuego[JuegoConfianza];

export type EntradaDecision = { [J in JuegoConfianza]: { ronda: Ronda; juego: J; decision: DecisionPorJuego[J] } }[JuegoConfianza];

/** Detalle de cada resultado (confianza_resultado.schema.json, $defs). */
export type DetalleDictador = {
  como_quien_da: { diste: number; te_quedaste: number };
  como_quien_recibe: { recibiste: number };
};
export type DetalleUltimatum = {
  como_quien_propone: { ofreciste: number; aceptada: boolean; ganaste: number };
  como_quien_responde: { te_ofrecieron: number; tu_minimo: number; aceptaste: boolean; ganaste: number };
};
export type DetalleConfianza = {
  como_quien_envia: { enviaste: number; llego_triplicado: number; te_devolvieron: number; ganaste: number };
  como_quien_recibe: { te_enviaron: number; recibiste_triplicado: number; devolviste: number; ganaste: number };
};
export type DetalleBienes = {
  aportaste: number;
  aportes_otros: number[];
  total: number;
  umbral: number;
  se_logro: boolean;
  fondo: number;
  a_cada_uno: number;
  te_quedaste: number;
  ganaste: number;
};
export type DetallePorJuego = {
  dictador: DetalleDictador;
  ultimatum: DetalleUltimatum;
  confianza: DetalleConfianza;
  bienes_publicos: DetalleBienes;
};

type Comun = {
  ronda: Ronda;
  nombre: string;
  fichas: number;
  contraparte: Contraparte;
  explicacion: string;
  decidido: string;
  pagado: string;
};

/** confianza_resultado.schema.json */
export type ResultadoConfianza = { [J in JuegoConfianza]: Comun & { juego: J; detalle: DetallePorJuego[J] } }[JuegoConfianza];

export type PendienteConfianza = { ronda: Ronda; juego: JuegoConfianza; nombre: string; listo_desde: string };

/** confianza_resultados.schema.json: GET /v1/confianza/resultados */
export type ResultadosConfianza = {
  resultados: ResultadoConfianza[];
  pendientes: PendienteConfianza[];
  fichas_totales: number;
  xp_bonus: number;
};

/** confianza_decision_guardada.schema.json: POST /v1/confianza/decisiones */
export type DecisionGuardada = {
  ronda: Ronda;
  juego: JuegoConfianza;
  decision: Decision;
  decidido: string;
  resultado_desde: string;
  resultado: ResultadoConfianza | null;
};

export type PuntoConsentimiento = { titulo: string; texto: string };
export type TextoConsentimiento = {
  version: string;
  titulo: string;
  introduccion: string;
  puntos: PuntoConsentimiento[];
  cuando: string;
};

export type JuegoDeRonda = { juego: JuegoConfianza; nombre: string; hecho: boolean; resultado_listo: boolean };
export type RondaConfianza = {
  ronda: Ronda;
  nombre: string;
  estado: EstadoRonda;
  abre: string | null;
  juegos: JuegoDeRonda[];
};

/** confianza_estado.schema.json: GET /v1/confianza/estado */
export type EstadoConfianza = {
  consentimiento: { aceptado: boolean; version_aceptada: string | null; texto: TextoConsentimiento };
  ronda_disponible: Ronda | null;
  pendientes: JuegoConfianza[];
  hechos: JuegoConfianza[];
  rondas: RondaConfianza[];
  fichas_totales: number;
  resultados_listos: number;
};

/** confianza_popup.schema.json */
export type Popup = { mostrar: boolean };

/** confianza_inicio_practica.schema.json */
export type OrigenInicio = "popup_random" | "boton_normal";

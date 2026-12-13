// Tipos de los contratos del panel (contratos/schemas/aprendizaje_panel.schema.json y aprendizaje_simulacion.schema.json).

type Pequeno = { pequeno: boolean };

export type DominioGrupo = Pequeno & {
  id: string;
  nombre: string;
  personas: number | null;
  p_dominio: number | null;
  dominadas_pct: number | null;
};

export type Repaso = Pequeno & { dias: number; respuestas: number | null; personas: number | null; aciertos_pct: number | null };

export type IndicadorOficial = {
  id: "uso_activo_mensual" | "recordacion_3_meses" | "cuidadores_recurrentes" | "satisfaccion_laboral";
  nombre: string;
  valor: number | null;
  unidad: "porcentaje" | "puntos";
  denominador: number | null;
  denominador_texto: string;
  periodo: string;
  estado: "dato_real" | "sinteticos" | "pendiente";
  pequeno: boolean;
  definicion: string;
  nota: string | null;
  detalle: string | null;
};

export type PanelAprendizaje = {
  generado: string;
  minimo_grupo: number;
  sinteticos: { incluidos: boolean; personas: number; aviso: string | null };
  indicadores: IndicadorOficial[];
  uso: {
    semanas: (Pequeno & { semana: string; personas_activas: number | null })[];
    activo_mensual: Pequeno & {
      personas: number | null;
      personas_activas: number | null;
      porcentaje: number | null;
      habito_pct: number | null;
      racha_media: number | null;
    };
  };
  entidades: (Pequeno & {
    entidad: string;
    personas: number | null;
    activas_semana: number | null;
    practicas_semana: number | null;
    practicas_por_persona: number | null;
    habilidad_mas_debil: string | null;
  })[];
  dimensiones: DominioGrupo[];
  habilidades: (DominioGrupo & { dimension: "tecnica" | "socioemocional" | "estrategica" })[];
  recordacion: Repaso;
  repasos: Repaso[];
  juegos: (Pequeno & { juego: string; nombre: string; tipo: string; partidas: number | null; personas: number | null })[];
};

export type PuntoCurva = { sesion: number; dominio_real: number; dominio_estimado: number; error_bkt: number };

export type Estrategia = {
  nombre: string;
  sesiones_hasta_dominar: { mediana: number | null; promedio: number | null; dominaron_pct: number };
  error_bkt_final: number;
  curva: PuntoCurva[];
};

export type Simulacion = {
  generado: string;
  parametros: { aprendices: number; sesiones: number; retos_por_sesion: number; habilidades: number; retos_por_habilidad: number; semilla: number };
  umbral: number;
  estrategias: { adaptativo: Estrategia; orden_fijo: Estrategia };
  conclusion: string;
  sintetico: true;
};

export type OpcionSinteticos = "incluir" | "excluir";

export const PEQUENO = "grupo pequeño";

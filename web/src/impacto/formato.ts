// Textos del panel de confianza e impacto, en lenguaje claro para la Secretaría General (no para economistas).
import type {
  CampoDecision,
  Coeficiente,
  EstimacionLista,
  JuegoConfianza,
  Medida,
  Resultado,
  Ronda,
  VariableGemelo,
} from "./tipos";

export const RONDAS: readonly Ronda[] = ["base", "semana4", "semana8"];

export const NOMBRE_RONDA: Record<Ronda, string> = {
  base: "Al entrar",
  semana4: "Semana 4",
  semana8: "Semana 8",
};

export const MEDIDAS: Record<Medida, { nombre: string; descripcion: string; articulo?: "el" }> = {
  prosocialidad: {
    nombre: "Prosocialidad",
    descripcion: "Promedio de generosidad, equidad, confiabilidad y cooperación.",
  },
  confianza: { nombre: "Confianza", descripcion: "Cuánto le envía a un colega en el juego de confianza." },
  confiabilidad: { nombre: "Confiabilidad", descripcion: "Cuánto devuelve de lo que recibe en el juego de confianza." },
  generosidad: { nombre: "Generosidad", descripcion: "Cuánto regala en el dictador, sin esperar nada." },
  confianza_neta: {
    nombre: "Confianza neta",
    descripcion: "Confianza menos generosidad: lo que envía porque confía, no por regalar.",
  },
  equidad: { nombre: "Equidad", descripcion: "Cuánto ofrece al repartir en el ultimátum." },
  minimo_aceptable: {
    nombre: "Mínimo aceptable",
    descripcion: "La oferta más baja que acepta en el ultimátum.",
    articulo: "el",
  },
  cooperacion: { nombre: "Cooperación", descripcion: "Cuánto aporta al fondo común en bienes públicos." },
  dominio: {
    nombre: "Dominio",
    descripcion: "Qué tanto domina las 10 habilidades (P(L) promedio del motor).",
    articulo: "el",
  },
  practica: { nombre: "Práctica", descripcion: "Prácticas completadas desde que entró (juegos y preguntas)." },
};

/** Las medidas que se pueden graficar (de 0 a 100 puntos; la confianza neta puede ser negativa). */
export const MEDIDAS_GRAFICA: readonly Medida[] = [
  "prosocialidad",
  "confianza",
  "confiabilidad",
  "generosidad",
  "confianza_neta",
  "equidad",
  "cooperacion",
  "dominio",
];

/** Las tarjetas grandes, en orden. */
export const RESULTADOS_TARJETA: readonly Resultado[] = ["prosocialidad", "confianza_neta", "dominio"];

export const NOMBRE_JUEGO: Record<JuegoConfianza, string> = {
  dictador: "Dictador",
  ultimatum: "Ultimátum",
  confianza: "Confianza",
  bienes_publicos: "Bienes públicos",
};

export const NOMBRE_CAMPO: Record<CampoDecision, string> = {
  da: "Fichas que regala",
  oferta: "Fichas que ofrece",
  minimo_aceptable: "Oferta mínima que acepta",
  envia: "Fichas que envía",
  aporta: "Fichas que aporta al fondo",
};

export const NOMBRE_VARIABLE: Record<VariableGemelo, string> = {
  dominio_tecnica: "habilidades técnicas",
  dominio_socioemocional: "habilidades socioemocionales",
  dominio_estrategica: "habilidades estratégicas",
  confianza: "confianza",
  confiabilidad: "confiabilidad",
  generosidad: "generosidad",
  equidad: "equidad",
  cooperacion: "cooperación",
  practica_semanal: "práctica por semana",
};

const UN_DECIMAL = new Intl.NumberFormat("es-CO", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const ENTERO = new Intl.NumberFormat("es-CO", { maximumFractionDigits: 0 });
const HASTA_UN_DECIMAL = new Intl.NumberFormat("es-CO", { maximumFractionDigits: 1 });
const CUATRO = new Intl.NumberFormat("es-CO", { minimumFractionDigits: 4, maximumFractionDigits: 4 });

/** Un índice de 0 a 1 como puntos de 100, con un decimal: 0,4827 → «48,3». */
export function puntos(valor: number): string {
  return UN_DECIMAL.format(valor * 100);
}

/** Un valor de la medida para mostrar: puntos para los índices, veces para la práctica. */
export function valorMedida(medida: Medida, valor: number | null): string {
  if (valor === null) return "Sin dato";
  if (medida === "practica") return `${HASTA_UN_DECIMAL.format(valor)} prácticas`;
  return puntos(valor);
}

/** Un número con un decimal, con signo si es positivo: «+3,5». */
export function conSigno(valor: number): string {
  const texto = UN_DECIMAL.format(Math.abs(valor));
  if (texto === UN_DECIMAL.format(0)) return texto;
  return `${valor > 0 ? "+" : "−"}${texto}`;
}

export function coeficienteTecnico(c: Coeficiente): string {
  return `${CUATRO.format(c.valor)} (EE ${CUATRO.format(c.ee)}; IC ${CUATRO.format(c.ic_bajo)} a ${CUATRO.format(c.ic_alto)})`;
}

export function numero(valor: number, decimales = 1): string {
  return new Intl.NumberFormat("es-CO", { maximumFractionDigits: decimales }).format(valor);
}

export function entero(valor: number): string {
  return ENTERO.format(valor);
}

/** Qué dice el intervalo: sube, baja o no se puede afirmar todavía. */
export type Veredicto = "sube" | "baja" | "incierto";

export function veredicto(c: Coeficiente): Veredicto {
  if (c.ic_bajo > 0) return "sube";
  if (c.ic_alto < 0) return "baja";
  return "incierto";
}

export const PRACTICAS_FRASE = 10;

function nombreConArticulo(resultado: Resultado): string {
  const { nombre, articulo = "la" } = MEDIDAS[resultado];
  return `${articulo} ${nombre.toLocaleLowerCase("es-CO")}`;
}

const intervaloPuntos = (c: Coeficiente, escala: number) =>
  `entre ${conSigno(c.ic_bajo * escala)} y ${conSigno(c.ic_alto * escala)}, con 95 % de confianza`;

/**
 * La conclusión principal (el ITT, el efecto de recibir la invitación) en una frase. En la simulación habla de la
 * simulación y dice el efecto verdadero; con datos reales va en condicional: todavía no hay piloto.
 */
export function fraseItt(e: EstimacionLista, simulacion: boolean): string {
  const nombre = nombreConArticulo(e.resultado);
  const valor = UN_DECIMAL.format(Math.abs(e.itt.valor * 100));
  const intervalo = intervaloPuntos(e.itt, 100);
  if (simulacion && e.verdadero) {
    return `En la simulación, el método recupera un efecto de la invitación de ${conSigno(e.itt.valor * 100)} puntos de 100 en ${nombre} (${intervalo}); el verdadero es ${conSigno(e.verdadero.itt * 100)}. En el piloto mediremos este efecto con personas reales.`;
  }
  const v = veredicto(e.itt);
  if (v === "incierto") {
    return `Con estos datos no se puede afirmar que la invitación cambie ${nombre}: el efecto estaría ${intervalo.replace(", con 95 % de confianza", "")} puntos de 100.`;
  }
  return `Recibir la invitación ${v === "sube" ? "subiría" : "bajaría"} ${nombre} en ${valor} puntos de 100 (${intervalo}).`;
}

/** El 2SLS (secundario), por cada 10 prácticas completadas, con el verdadero si es la simulación. */
export function fraseLate(e: EstimacionLista, simulacion: boolean): string {
  const escala = PRACTICAS_FRASE * 100;
  const verdadero = simulacion && e.verdadero ? `; el verdadero es ${conSigno(e.verdadero.efecto * escala)}` : "";
  return `En quienes practican más por la invitación (LATE): ${conSigno(e.efecto.valor * escala)} puntos por cada ${PRACTICAS_FRASE} prácticas completadas (${intervaloPuntos(e.efecto, escala)}${verdadero}).`;
}

/** Lo de la invitación (primera etapa), en una frase. */
export function fraseInvitacion(e: EstimacionLista): string {
  const veces = e.primera_etapa.valor;
  const ronda = NOMBRE_RONDA[e.ronda].toLocaleLowerCase("es-CO");
  if (veces <= 0) return `Quienes recibieron la invitación no practicaron más que los demás hasta la ${ronda}.`;
  return `Quienes recibieron la invitación completaron ${HASTA_UN_DECIMAL.format(veces)} prácticas más hasta la ${ronda}.`;
}

/** La similitud coseno (de −1 a 1) en palabras y como porcentaje de parecido ((1 + s) / 2). */
export function parecido(similitud: number): { porcentaje: string; texto: string } {
  const porcentaje = `${ENTERO.format(((1 + similitud) / 2) * 100)} %`;
  if (similitud >= 0.7) return { porcentaje, texto: "Muy parecidos" };
  if (similitud >= 0.3) return { porcentaje, texto: "Parecidos" };
  if (similitud >= 0) return { porcentaje, texto: "Algo parecidos" };
  return { porcentaje, texto: "Poco parecidos: no hay un gemelo claro" };
}

/** Tope «redondo» del eje: el menor de 10, 20, 25, 50, 100… (por su potencia de 10) que cubre `maximo`. */
export function topeRedondo(maximo: number): number {
  if (maximo <= 0) return 1;
  const potencia = 10 ** Math.floor(Math.log10(maximo));
  for (const paso of [1, 2, 2.5, 5, 10]) {
    if (paso * potencia >= maximo) return paso * potencia;
  }
  return 10 * potencia;
}

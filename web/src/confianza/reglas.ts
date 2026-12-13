// Reglas de los juegos de confianza: las mismas de api/app/confianza/juegos.py. El front las usa para las vistas
// previas («si tu colega acepta, ganas 6») y el servidor falso para pagar. Quien paga de verdad es la API.
import type {
  DecisionBienes,
  DecisionConfianza,
  DecisionDictador,
  DecisionUltimatum,
  DetalleBienes,
  DetalleConfianza,
  DetalleDictador,
  DetallePorJuego,
  DetalleUltimatum,
  JuegoConfianza,
  Ronda,
} from "./tipos";

export const FICHAS = 10;
export const TRIPLE = 3;
export const TAMANO_GRUPO = 4;
export const UMBRAL = 20;
/** 3, 6, …, 30: lo que le puede llegar a quien recibe en el juego de confianza. */
export const RECIBIDOS = Array.from({ length: FICHAS }, (_, i) => TRIPLE * (i + 1));
export const JUEGOS: readonly JuegoConfianza[] = ["dictador", "ultimatum", "confianza", "bienes_publicos"];
export const RONDAS: readonly Ronda[] = ["base", "semana4", "semana8"];

/** Nombre en pantalla (el mismo de api/app/confianza/textos.py) y qué mide, para la tarjeta de cada juego. */
export const INFO_JUEGO: Record<JuegoConfianza, { nombre: string; resumen: string }> = {
  dictador: { nombre: "Reparte", resumen: "Reparte 10 fichas entre tú y un colega." },
  ultimatum: { nombre: "La oferta", resumen: "Propón un reparto. Si tu colega no lo acepta, nadie gana." },
  confianza: { nombre: "Confía y triplica", resumen: "Lo que envías llega triplicado. ¿Cuánto devolverías tú?" },
  bienes_publicos: { nombre: "Fondo común", resumen: "Grupo de 4: si juntan 20, el fondo se duplica." },
};

export const NOMBRE_RONDA: Record<Ronda, string> = { base: "Línea base", semana4: "Semana 4", semana8: "Semana 8" };

export const limitar = (n: number, min = 0, max = FICHAS) => Math.min(max, Math.max(min, Math.round(n)));

const devuelto = (tabla: Record<string, number>, enviado: number) => (enviado > 0 ? (tabla[String(TRIPLE * enviado)] ?? 0) : 0);

export function pagoDictador(propia: DecisionDictador, otra: DecisionDictador): [number, DetalleDictador] {
  return [
    FICHAS - propia.da + otra.da,
    { como_quien_da: { diste: propia.da, te_quedaste: FICHAS - propia.da }, como_quien_recibe: { recibiste: otra.da } },
  ];
}

export function pagoUltimatum(propia: DecisionUltimatum, otra: DecisionUltimatum): [number, DetalleUltimatum] {
  const aceptada = propia.oferta >= otra.minimo_aceptable;
  const aceptaste = otra.oferta >= propia.minimo_aceptable;
  const propone = { ofreciste: propia.oferta, aceptada, ganaste: aceptada ? FICHAS - propia.oferta : 0 };
  const responde = {
    te_ofrecieron: otra.oferta,
    tu_minimo: propia.minimo_aceptable,
    aceptaste,
    ganaste: aceptaste ? otra.oferta : 0,
  };
  return [propone.ganaste + responde.ganaste, { como_quien_propone: propone, como_quien_responde: responde }];
}

export function pagoConfianza(propia: DecisionConfianza, otra: DecisionConfianza): [number, DetalleConfianza] {
  const teDevolvieron = devuelto(otra.devuelve, propia.envia);
  const devolviste = devuelto(propia.devuelve, otra.envia);
  const envia = {
    enviaste: propia.envia,
    llego_triplicado: TRIPLE * propia.envia,
    te_devolvieron: teDevolvieron,
    ganaste: FICHAS - propia.envia + teDevolvieron,
  };
  const recibe = {
    te_enviaron: otra.envia,
    recibiste_triplicado: TRIPLE * otra.envia,
    devolviste,
    ganaste: TRIPLE * otra.envia - devolviste,
  };
  return [envia.ganaste + recibe.ganaste, { como_quien_envia: envia, como_quien_recibe: recibe }];
}

export function pagoBienes(propia: DecisionBienes, otras: DecisionBienes[]): [number, DetalleBienes] {
  const aportesOtros = otras.map((o) => o.aporta).sort((a, b) => b - a);
  const total = propia.aporta + aportesOtros.reduce((s, n) => s + n, 0);
  const seLogro = total >= UMBRAL;
  const fondo = seLogro ? 2 * total : 0;
  const aCadaUno = Math.ceil(fondo / TAMANO_GRUPO); // media ficha, a favor de cada uno
  const ganaste = FICHAS - propia.aporta + aCadaUno;
  return [
    ganaste,
    {
      aportaste: propia.aporta,
      aportes_otros: aportesOtros,
      total,
      umbral: UMBRAL,
      se_logro: seLogro,
      fondo,
      a_cada_uno: aCadaUno,
      te_quedaste: FICHAS - propia.aporta,
      ganaste,
    },
  ];
}

/** Una tabla de devolución completa con el mismo valor proporcional (para ejemplos y el servidor falso). */
export function tablaProporcional(proporcion: number): Record<string, number> {
  return Object.fromEntries(RECIBIDOS.map((r) => [String(r), Math.round(r * proporcion)]));
}

/** true si la tabla trae los 10 montos y ninguno pasa de lo que llega. */
export function tablaCompleta(tabla: Record<string, number | null>): tabla is Record<string, number> {
  return RECIBIDOS.every((r) => {
    const v = tabla[String(r)];
    return typeof v === "number" && Number.isInteger(v) && v >= 0 && v <= r;
  });
}

/** «1 ficha», «3 fichas». */
export const fichas = (n: number) => (n === 1 ? "1 ficha" : `${n} fichas`);

/** «domingo 13 de diciembre» a partir de "2026-12-13" (fecha de Bogotá, sin hora). */
export function fechaLarga(iso: string): string {
  const [a, m, d] = iso.split("-").map(Number);
  const fecha = new Date(Date.UTC(a!, (m ?? 1) - 1, d ?? 1, 12));
  return fecha
    .toLocaleDateString("es-CO", { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" })
    .replace(",", "");
}

/** Lo que pasó, en una o dos frases (el mismo texto de `explicar` en api/app/confianza/juegos.py). */
export function explicar<J extends JuegoConfianza>(juego: J, detalle: DetallePorJuego[J]): string {
  if (juego === "dictador") {
    const d = detalle as DetalleDictador;
    return `Diste ${fichas(d.como_quien_da.diste)} y te quedaste con ${d.como_quien_da.te_quedaste}. Tu colega te dio ${fichas(d.como_quien_recibe.recibiste)}.`;
  }
  if (juego === "ultimatum") {
    const { como_quien_propone: p, como_quien_responde: r } = detalle as DetalleUltimatum;
    const propuesta = p.aceptada
      ? `Ofreciste ${fichas(p.ofreciste)} y tu colega aceptó: ganaste ${p.ganaste}.`
      : `Ofreciste ${fichas(p.ofreciste)} y tu colega no aceptó: nadie ganó en esa parte.`;
    const respuesta = r.aceptaste
      ? `Te ofrecieron ${r.te_ofrecieron} y aceptaste.`
      : `Te ofrecieron ${r.te_ofrecieron}, menos de tu mínimo (${r.tu_minimo}), y no aceptaste.`;
    return `${propuesta} ${respuesta}`;
  }
  if (juego === "confianza") {
    const { como_quien_envia: e, como_quien_recibe: r } = detalle as DetalleConfianza;
    const enviar = e.enviaste
      ? `Enviaste ${e.enviaste}, llegaron ${e.llego_triplicado} y te devolvieron ${e.te_devolvieron}.`
      : "No enviaste fichas: te quedaste con tus 10.";
    const recibir = r.te_enviaron
      ? `Te enviaron ${r.te_enviaron}, recibiste ${r.recibiste_triplicado} y devolviste ${r.devolviste}.`
      : "Tu colega no te envió fichas.";
    return `${enviar} ${recibir}`;
  }
  const b = detalle as DetalleBienes;
  return b.se_logro
    ? `Entre los 4 aportaron ${b.total} y llegaron a la meta de ${b.umbral}: el fondo se duplicó a ${b.fondo} y a cada uno le tocaron ${b.a_cada_uno}.`
    : `Entre los 4 aportaron ${b.total}, no llegaron a ${b.umbral} y el fondo se perdió. Te quedaste con las ${b.te_quedaste} que no aportaste.`;
}

// Servidor falso de los juegos de confianza y del pop-up (contratos/README.md, «Juegos de confianza»).
// Se porta como la cuenta demo: todas las rondas abiertas y el resultado al instante, contra jugadores sintéticos.
import { http, HttpResponse } from "msw";
import estadoNuevo from "../../contratos/ejemplos/confianza_estado.nuevo.json";
import noAutenticado from "../../contratos/ejemplos/error.no_autenticado.json";
import sinPermiso from "../../contratos/ejemplos/error.sin_permiso.json";
import {
  INFO_JUEGO,
  JUEGOS,
  NOMBRE_RONDA,
  RONDAS,
  explicar,
  pagoBienes,
  pagoConfianza,
  pagoDictador,
  pagoUltimatum,
  tablaProporcional,
} from "../src/confianza/reglas";
import type {
  DecisionGuardada,
  DecisionPorJuego,
  EntradaDecision,
  EstadoConfianza,
  JuegoConfianza,
  ResultadoConfianza,
  ResultadosConfianza,
  Ronda,
  TextoConsentimiento,
} from "../src/confianza/tipos";
import { rolDeTokenSimulado } from "../src/sesion/fuentes";

const TEXTO = estadoNuevo.consentimiento.texto as TextoConsentimiento;

/** Decisiones de los jugadores sintéticos del servidor falso (valores típicos de la literatura). */
const SINTETICOS: { [J in JuegoConfianza]: DecisionPorJuego[J][] } = {
  dictador: [{ da: 3 }],
  ultimatum: [{ oferta: 4, minimo_aceptable: 3 }],
  confianza: [{ envia: 5, devuelve: tablaProporcional(1 / 3) }],
  bienes_publicos: [{ aporta: 6 }, { aporta: 5 }, { aporta: 4 }],
};

type Guardada = DecisionGuardada & { resultado: ResultadoConfianza };

let aceptado = false;
let popupVisto = false;
let decisiones = new Map<string, Guardada>();

/** Vuelve al estado inicial (para las pruebas). */
export function reiniciarConfianzaFalsa(opciones: { aceptado?: boolean } = {}) {
  aceptado = opciones.aceptado ?? false;
  popupVisto = false;
  decisiones = new Map();
}

/** En la app con mocks el pop-up sale una vez; en las pruebas, solo si la prueba lo pide. */
let popupActivo = import.meta.env.MODE !== "test";
export function popupFalso(activo: boolean) {
  popupActivo = activo;
}

const hoy = () => new Date().toISOString().slice(0, 10);
const error = (codigo: string, mensaje: string, status: number) =>
  HttpResponse.json({ error: { codigo, mensaje, reintentable: false } }, { status });

function soloUsuario(request: Request): Response | undefined {
  const rol = rolDeTokenSimulado((request.headers.get("Authorization") ?? "").replace(/^Bearer\s+/i, ""));
  if (!rol) return HttpResponse.json(noAutenticado, { status: 401 });
  if (rol !== "usuario") return HttpResponse.json(sinPermiso, { status: 403 });
  return undefined;
}

function pagar(entrada: EntradaDecision): ResultadoConfianza {
  const ahora = new Date().toISOString();
  const comun = { ronda: entrada.ronda, nombre: INFO_JUEGO[entrada.juego].nombre, contraparte: "sintetico" as const };
  const fin = { decidido: ahora, pagado: ahora };
  switch (entrada.juego) {
    case "dictador": {
      const [fichas, detalle] = pagoDictador(entrada.decision, SINTETICOS.dictador[0]!);
      return { ...comun, juego: "dictador", fichas, detalle, explicacion: explicar("dictador", detalle), ...fin };
    }
    case "ultimatum": {
      const [fichas, detalle] = pagoUltimatum(entrada.decision, SINTETICOS.ultimatum[0]!);
      return { ...comun, juego: "ultimatum", fichas, detalle, explicacion: explicar("ultimatum", detalle), ...fin };
    }
    case "confianza": {
      const [fichas, detalle] = pagoConfianza(entrada.decision, SINTETICOS.confianza[0]!);
      return { ...comun, juego: "confianza", fichas, detalle, explicacion: explicar("confianza", detalle), ...fin };
    }
    case "bienes_publicos": {
      const [fichas, detalle] = pagoBienes(entrada.decision, SINTETICOS.bienes_publicos);
      const explicacion = explicar("bienes_publicos", detalle);
      return { ...comun, juego: "bienes_publicos", fichas, detalle, explicacion, ...fin };
    }
  }
}

function construirEstado(): EstadoConfianza {
  const hecho = (r: Ronda, j: JuegoConfianza) => decisiones.has(`${r}:${j}`);
  const completa = (r: Ronda) => JUEGOS.every((j) => hecho(r, j));
  const disponible = RONDAS.find((r) => !completa(r)) ?? "base";
  const listos = [...decisiones.values()];
  return {
    consentimiento: { aceptado, version_aceptada: aceptado ? TEXTO.version : null, texto: TEXTO },
    ronda_disponible: disponible,
    pendientes: JUEGOS.filter((j) => !hecho(disponible, j)),
    hechos: JUEGOS.filter((j) => hecho(disponible, j)),
    rondas: RONDAS.map((r) => ({
      ronda: r,
      nombre: NOMBRE_RONDA[r],
      estado: completa(r) ? "completa" : "abierta",
      abre: r === "base" ? hoy() : null,
      juegos: JUEGOS.map((j) => ({ juego: j, nombre: INFO_JUEGO[j].nombre, hecho: hecho(r, j), resultado_listo: hecho(r, j) })),
    })),
    fichas_totales: listos.reduce((s, d) => s + d.resultado.fichas, 0),
    resultados_listos: listos.length,
  };
}

function valida(cuerpo: unknown): cuerpo is EntradaDecision {
  if (typeof cuerpo !== "object" || cuerpo === null) return false;
  const { ronda, juego, decision } = cuerpo as Record<string, unknown>;
  return (
    RONDAS.includes(ronda as Ronda) &&
    JUEGOS.includes(juego as JuegoConfianza) &&
    typeof decision === "object" &&
    decision !== null
  );
}

export const manejadoresConfianza = [
  http.get("*/v1/confianza/estado", ({ request }) => soloUsuario(request) ?? HttpResponse.json(construirEstado())),

  http.post("*/v1/confianza/consentimiento", async ({ request }) => {
    const negado = soloUsuario(request);
    if (negado) return negado;
    const { version } = (await request.json()) as { version?: string };
    if (version !== TEXTO.version) return error("VALIDACION", "El texto cambió. Léelo de nuevo antes de aceptar.", 422);
    aceptado = true;
    return HttpResponse.json(construirEstado());
  }),

  http.post("*/v1/confianza/decisiones", async ({ request }) => {
    const negado = soloUsuario(request);
    if (negado) return negado;
    if (!aceptado) return error("SIN_PERMISO", "Antes de jugar, lee y acepta cómo funcionan los juegos.", 403);
    const cuerpo = await request.json();
    if (!valida(cuerpo)) return error("VALIDACION", "Revisa tu decisión.", 422);
    const resultado = pagar(cuerpo);
    const guardada: Guardada = {
      ronda: cuerpo.ronda,
      juego: cuerpo.juego,
      decision: cuerpo.decision,
      decidido: resultado.decidido,
      resultado_desde: hoy(),
      resultado,
    };
    decisiones.set(`${cuerpo.ronda}:${cuerpo.juego}`, guardada);
    return HttpResponse.json(guardada);
  }),

  http.get("*/v1/confianza/resultados", ({ request }) => {
    const negado = soloUsuario(request);
    if (negado) return negado;
    const resultados = [...decisiones.values()]
      .map((d) => d.resultado)
      .sort((a, b) => RONDAS.indexOf(a.ronda) - RONDAS.indexOf(b.ronda) || JUEGOS.indexOf(a.juego) - JUEGOS.indexOf(b.juego));
    const fichas = resultados.reduce((s, r) => s + r.fichas, 0);
    const cuerpo: ResultadosConfianza = { resultados, pendientes: [], fichas_totales: fichas, xp_bonus: fichas };
    return HttpResponse.json(cuerpo);
  }),

  http.get("*/v1/confianza/popup", ({ request }) => {
    return soloUsuario(request) ?? HttpResponse.json({ mostrar: popupActivo && !popupVisto });
  }),

  http.post("*/v1/confianza/popup/visto", ({ request }) => {
    const negado = soloUsuario(request);
    if (negado) return negado;
    popupVisto = true;
    return new HttpResponse(null, { status: 204 });
  }),

  http.post("*/v1/confianza/popup/respuesta", ({ request }) => {
    return soloUsuario(request) ?? new HttpResponse(null, { status: 204 });
  }),

  http.post("*/v1/practica/inicio", ({ request }) => soloUsuario(request) ?? new HttpResponse(null, { status: 204 })),
];

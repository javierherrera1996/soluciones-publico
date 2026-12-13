// Servidor falso del hábito (HAC-39 y HAC-41): parte de los ejemplos de contratos/ejemplos/ y guarda los cambios en
// memoria para que la pausa sume XP, la meta avance y la preferencia de la liga se note en la app.
import { http, HttpResponse } from "msw";
import noAutenticado from "../../../contratos/ejemplos/error.no_autenticado.json";
import sinPermiso from "../../../contratos/ejemplos/error.sin_permiso.json";
import estadoEjemplo from "../../../contratos/ejemplos/gamificacion_estado.json";
import ligaEjemplo from "../../../contratos/ejemplos/liga_semanal.json";
import { rolDeTokenSimulado } from "../sesion/fuentes";
import { esMomento, type GamificacionEstado, type LigaSemanal } from "./tipos";

type Estado = { juego: GamificacionEstado; liga: LigaSemanal; enLiga: boolean; pausaHoy: boolean };

const inicial = (): Estado => ({
  juego: structuredClone(estadoEjemplo) as GamificacionEstado,
  liga: structuredClone(ligaEjemplo) as LigaSemanal,
  enLiga: true,
  pausaHoy: false,
});

let estado = inicial();

/** Vuelve a los ejemplos de contratos/ (para las pruebas). */
export function reiniciarGamificacion() {
  reiniciarEncuesta();
  estado = inicial();
}

const error = (codigo: string, mensaje: string, status: number) =>
  HttpResponse.json({ error: { codigo, mensaje, reintentable: false } }, { status });

function negar(request: Request): Response | undefined {
  const rol = rolDeTokenSimulado((request.headers.get("Authorization") ?? "").replace(/^Bearer\s+/i, ""));
  if (!rol) return HttpResponse.json(noAutenticado, { status: 401 });
  if (rol !== "usuario") return HttpResponse.json(sinPermiso, { status: 403 });
  return undefined;
}

function ligaVisible(): LigaSemanal {
  if (!estado.enLiga) {
    return { ...estado.liga, participa: false, division: null, grupo: null, jugadores: [], cupos: { suben: 0, bajan: 0 }, hay_sinteticos: false };
  }
  // La XP propia de la tabla sigue a la del estado (la pausa suma).
  const jugadores = estado.liga.jugadores
    .map((j) => (j.soy_yo ? { ...j, xp_semana: estado.juego.xp_semana } : j))
    .sort((a, b) => b.xp_semana - a.xp_semana || a.alias.localeCompare(b.alias, "es"))
    .map((j, i) => ({ ...j, posicion: i + 1 }));
  return { ...estado.liga, jugadores };
}

function resumenLiga(): GamificacionEstado["liga"] {
  const liga = ligaVisible();
  const yo = liga.jugadores.find((j) => j.soy_yo);
  return liga.participa
    ? { participa: true, division: liga.division, posicion: yo?.posicion ?? null, jugadores: liga.jugadores.length }
    : { participa: false, division: null, posicion: null, jugadores: null };
}

const salida = () => ({ ...estado.juego, liga: resumenLiga() });

export const manejadoresGamificacion = [
  http.get("*/v1/gamificacion", ({ request }) => negar(request) ?? HttpResponse.json(salida())),

  http.get("*/v1/liga", ({ request }) => negar(request) ?? HttpResponse.json(ligaVisible())),

  http.patch("*/v1/liga/preferencia", async ({ request }) => {
    const negado = negar(request);
    if (negado) return negado;
    const cuerpo = (await request.json().catch(() => null)) as { en_liga?: unknown } | null;
    if (!cuerpo || typeof cuerpo.en_liga !== "boolean" || Object.keys(cuerpo).length !== 1) {
      return error("VALIDACION", "Revisa los datos enviados.", 422);
    }
    estado.enLiga = cuerpo.en_liga;
    return HttpResponse.json({ en_liga: estado.enLiga });
  }),

  http.post("*/v1/pausa", async ({ request }) => {
    const negado = negar(request);
    if (negado) return negado;
    const cuerpo = (await request.json().catch(() => null)) as { segundos?: unknown; momento?: unknown } | null;
    const segundos = cuerpo?.segundos;
    if (typeof segundos !== "number" || segundos < 10 || segundos > 600) {
      return error("VALIDACION", "Revisa los datos enviados.", 422);
    }
    const j = estado.juego;
    if (!estado.pausaHoy) {
      estado.pausaHoy = true;
      j.xp_total += 5;
      j.xp_semana += 5;
      j.xp_hoy += 5;
    }
    if (esMomento(cuerpo?.momento)) {
      const m = j.meta_diaria.momentos.find((x) => x.momento === cuerpo.momento);
      if (m) m.hecho = true;
      j.meta_diaria.hechos = j.meta_diaria.momentos.filter((x) => x.hecho).length;
      j.meta_diaria.cumplida = j.meta_diaria.hechos === 3;
    }
    while (j.xp_total >= j.nivel.xp_hasta) {
      const n = j.nivel.numero + 1;
      j.nivel = { numero: n, xp_desde: 25 * n * (n - 1), xp_hasta: 25 * (n + 1) * n };
    }
    return HttpResponse.json(salida());
  }),
];

let encuestaPendiente = true;
export function reiniciarEncuesta() {
  encuestaPendiente = true;
}

const ITEMS = [
  { id: "preparado", texto: "Me siento preparado/a para atender casos difíciles" },
  { id: "valorado", texto: "Siento que mi trabajo de atención a la ciudadanía es valorado" },
  { id: "satisfecho", texto: "En general, estoy satisfecho/a con mi trabajo" },
];
const estadoEncuesta = () => ({
  pendiente: encuestaPendiente,
  motivo: encuestaPendiente ? "primera" : null,
  items: ITEMS,
  minimo: 1,
  maximo: 5,
  ultima: encuestaPendiente ? null : "2026-12-12",
  proxima: encuestaPendiente ? "2026-12-12" : "2027-01-09",
});

manejadoresGamificacion.push(
  http.get("*/v1/gamificacion/encuesta", ({ request }) => negar(request) ?? HttpResponse.json(estadoEncuesta())),
  http.post("*/v1/gamificacion/encuesta", async ({ request }) => {
    const negado = negar(request);
    if (negado) return negado;
    const c = (await request.json().catch(() => null)) as Record<string, unknown> | null;
    const notas = ["preparado", "valorado", "satisfecho"].map((k) => c?.[k] ?? null);
    const valido = c?.omitida === true ? notas.every((n) => n === null) : notas.some((n) => Number.isInteger(n) && (n as number) >= 1 && (n as number) <= 5);
    if (!valido) return error("VALIDACION", "Revisa los datos enviados.", 422);
    encuestaPendiente = false;
    return HttpResponse.json(estadoEncuesta());
  }),
);

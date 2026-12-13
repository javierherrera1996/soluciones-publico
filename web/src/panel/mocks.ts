// Servidor falso del panel de aprendizaje: el ejemplo de contratos/ con 200 jugadores sintéticos; sin ellos, solo las
// 4 personas reales del ejemplo, así que todo sale como «grupo pequeño».
import { http, HttpResponse } from "msw";
import panelEjemplo from "../../../contratos/ejemplos/aprendizaje_panel.json";
import noAutenticado from "../../../contratos/ejemplos/error.no_autenticado.json";
import sinPermiso from "../../../contratos/ejemplos/error.sin_permiso.json";
import { rolDeTokenSimulado } from "../sesion/fuentes";
import type { PanelAprendizaje } from "./tipos";

function negar(request: Request): Response | undefined {
  const rol = rolDeTokenSimulado((request.headers.get("Authorization") ?? "").replace(/^Bearer\s+/i, ""));
  if (!rol) return HttpResponse.json(noAutenticado, { status: 401 });
  if (rol !== "admin") return HttpResponse.json(sinPermiso, { status: 403 });
  return undefined;
}

/** El panel sin sintéticos: todos los grupos son pequeños (4 personas reales en el ejemplo). */
export function panelSoloReales(): PanelAprendizaje {
  const p = structuredClone(panelEjemplo) as PanelAprendizaje;
  const vacio = { pequeno: true };
  return {
    ...p,
    sinteticos: { incluidos: false, personas: 0, aviso: null },
    indicadores: p.indicadores.map((i) => ({
      ...i,
      valor: null,
      detalle: null,
      ...(i.id === "uso_activo_mensual"
        ? { pequeno: true, denominador: null, denominador_texto: "menos de 10 personas", estado: "dato_real" as const }
        : { pequeno: false, denominador: 0, estado: "pendiente" as const }),
    })),
    uso: {
      semanas: p.uso.semanas.map((s) => ({ ...s, personas_activas: null, ...vacio })),
      activo_mensual: { personas: null, personas_activas: null, porcentaje: null, habito_pct: null, racha_media: null, ...vacio },
    },
    entidades: [{ entidad: "Secretaría de Movilidad", personas: null, activas_semana: null, practicas_semana: null, practicas_por_persona: null, habilidad_mas_debil: null, ...vacio }],
    dimensiones: p.dimensiones.map((d) => ({ ...d, personas: null, p_dominio: null, dominadas_pct: null, ...vacio })),
    habilidades: p.habilidades.map((h) => ({ ...h, personas: null, p_dominio: null, dominadas_pct: null, ...vacio })),
    recordacion: { ...p.recordacion, respuestas: null, personas: null, aciertos_pct: null, ...vacio },
    repasos: p.repasos.map((r) => ({ ...r, respuestas: null, personas: null, aciertos_pct: null, ...vacio })),
    juegos: [],
  };
}

function csv(p: PanelAprendizaje): string {
  const filas = [["seccion", "grupo", "indicador", "valor"]];
  if (p.sinteticos.aviso) filas.push(["aviso", "", "datos", p.sinteticos.aviso]);
  const m = p.uso.activo_mensual;
  filas.push(["uso", "ultimos_30_dias", "uso_activo_mensual_pct", m.pequeno ? "grupo pequeño" : String(m.porcentaje)]);
  for (const h of p.habilidades) filas.push(["habilidad", h.nombre, "p_dominio", h.pequeno ? "grupo pequeño" : String(h.p_dominio)]);
  return filas.map((f) => f.join(",")).join("\n") + "\n";
}

const elegir = (request: Request) =>
  new URL(request.url).searchParams.get("sinteticos") === "excluir" ? panelSoloReales() : (panelEjemplo as PanelAprendizaje);

export const manejadoresPanel = [
  http.get("*/v1/panel/aprendizaje", ({ request }) => negar(request) ?? HttpResponse.json(elegir(request))),
  http.get("*/v1/panel/aprendizaje.csv", ({ request }) => {
    return (
      negar(request) ??
      new HttpResponse(csv(elegir(request)), { headers: { "Content-Type": "text/csv; charset=utf-8" } })
    );
  }),
];

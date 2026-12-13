// Panel de confianza e impacto falso (HAC-33 a HAC-36): GET /v1/admin/impacto y su CSV, como
// api/app/routers/impacto.py. «Todos» y «Solo sintéticos» devuelven los 200 jugadores sintéticos del ejemplo;
// «Solo reales», 18 personas inventadas (grupos pequeños y sin estimaciones todavía).
import { http, HttpResponse } from "msw";
import noAutenticado from "../../contratos/ejemplos/error.no_autenticado.json";
import sinPermiso from "../../contratos/ejemplos/error.sin_permiso.json";
import panelSintetico from "../../contratos/ejemplos/impacto_panel.json";
import panelReales from "../../contratos/ejemplos/impacto_panel.reales.json";
import type { Fuente, PanelImpacto } from "../src/impacto/tipos";
import { rolDeTokenSimulado } from "../src/sesion/fuentes";

function negar(request: Request): Response | undefined {
  const rol = rolDeTokenSimulado((request.headers.get("Authorization") ?? "").replace(/^Bearer\s+/i, ""));
  if (!rol) return HttpResponse.json(noAutenticado, { status: 401 });
  if (rol !== "admin") return HttpResponse.json(sinPermiso, { status: 403 });
  return undefined;
}

export function panelDeEjemplo(fuente: Fuente): PanelImpacto {
  if (fuente === "reales") return structuredClone(panelReales) as PanelImpacto;
  return { ...(structuredClone(panelSintetico) as PanelImpacto), fuente };
}

function fuenteDe(request: Request): Fuente | null {
  const valor = new URL(request.url).searchParams.get("fuente") ?? "todos";
  return valor === "todos" || valor === "sinteticos" || valor === "reales" ? valor : null;
}

const VALIDACION = {
  error: { codigo: "VALIDACION", mensaje: "fuente debe ser todos, sinteticos o reales.", reintentable: false },
};

/** Un CSV corto con las mismas columnas que la API. */
function csvDe(panel: PanelImpacto): string {
  const datos = panel.aviso ?? "Datos reales";
  const filas = [["seccion", "grupo", "ronda", "medida", "valor", "n", "detalle", "datos"].join(",")];
  for (const g of panel.indices) {
    for (const b of g.rondas) {
      filas.push(
        b.pequeno
          ? ["indices", g.nombre, b.ronda, "", "", "", "grupo pequeño (menos de 10 personas)", datos].join(",")
          : ["indices", g.nombre, b.ronda, "prosocialidad", String(b.valores.prosocialidad ?? ""), String(b.n), "", datos].join(","),
      );
    }
  }
  return `﻿${filas.join("\r\n")}\r\n`;
}

export const manejadoresImpacto = [
  http.get("*/v1/admin/impacto", ({ request }) => {
    const negado = negar(request);
    if (negado) return negado;
    const fuente = fuenteDe(request);
    if (!fuente) return HttpResponse.json(VALIDACION, { status: 422 });
    return HttpResponse.json(panelDeEjemplo(fuente));
  }),

  http.get("*/v1/admin/impacto/csv", ({ request }) => {
    const negado = negar(request);
    if (negado) return negado;
    const fuente = fuenteDe(request);
    if (!fuente) return HttpResponse.json(VALIDACION, { status: 422 });
    return new HttpResponse(csvDe(panelDeEjemplo(fuente)), {
      headers: {
        "Content-Type": "text/csv; charset=utf-8",
        "Content-Disposition": 'attachment; filename="impacto_agregados.csv"',
      },
    });
  }),
];

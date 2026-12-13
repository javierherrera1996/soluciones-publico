// Servidor falso del medidor de uso de la IA (GET /v1/admin/uso-ia/hoy): responde con contratos/ejemplos/uso_ia_hoy.json.
// Solo el rol admin. La fecha es la de hoy, para que el medidor no muestre un día viejo.
import { http, HttpResponse } from "msw";
import usoIaHoy from "../../contratos/ejemplos/uso_ia_hoy.json";
import noAutenticado from "../../contratos/ejemplos/error.no_autenticado.json";
import sinPermiso from "../../contratos/ejemplos/error.sin_permiso.json";
import { rolDeTokenSimulado } from "../src/sesion/fuentes";

function hoyBogota(): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "America/Bogota", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date());
}

export const manejadoresUsoIa = [
  http.get("*/v1/admin/uso-ia/hoy", ({ request }) => {
    const rol = rolDeTokenSimulado((request.headers.get("Authorization") ?? "").replace(/^Bearer\s+/i, ""));
    if (!rol) return HttpResponse.json(noAutenticado, { status: 401 });
    if (rol !== "admin") return HttpResponse.json(sinPermiso, { status: 403 });
    return HttpResponse.json({ ...usoIaHoy, fecha: hoyBogota() });
  }),
];

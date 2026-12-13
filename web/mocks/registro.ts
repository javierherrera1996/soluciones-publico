// Mocks de GET/PUT /v1/yo/registro y POST /v1/yo/registro/retirar, con estado en memoria (como la API: la
// constancia nunca se sobrescribe; retirar agrega una fila). reiniciarMockRegistro() lo deja pendiente.
import { http, HttpResponse } from "msw";
import pendiente from "../../contratos/ejemplos/registro.pendiente.json";
import noAutenticado from "../../contratos/ejemplos/error.no_autenticado.json";
import sinPermiso from "../../contratos/ejemplos/error.sin_permiso.json";
import type { Registro, RegistroEntrada } from "../src/onboarding/registro";
import { rolDeTokenSimulado } from "../src/sesion/fuentes";

type Fila = { acepta: boolean; version_texto: string; creado: string };

let estado: Registro = pendiente as Registro;
let completoEn: string | null = null;
export let constanciaMock: Fila[] = [];

export function reiniciarMockRegistro(): void {
  estado = { ...(pendiente as Registro) };
  completoEn = null;
  constanciaMock = [];
}
reiniciarMockRegistro();

function negar(request: Request): Response | undefined {
  const rol = rolDeTokenSimulado((request.headers.get("Authorization") ?? "").replace(/^Bearer\s+/i, ""));
  if (!rol) return HttpResponse.json(noAutenticado, { status: 401 });
  if (rol !== "usuario") return HttpResponse.json(sinPermiso, { status: 403 });
  return undefined;
}

function vista(): Registro {
  const ultima = constanciaMock.at(-1);
  const autoriza = !!ultima && ultima.acepta && ultima.version_texto === estado.texto.version;
  return {
    ...estado,
    autoriza,
    version_texto: ultima?.version_texto ?? null,
    autorizado_en: ultima?.creado ?? null,
    registro_completo: autoriza && completoEn !== null,
  };
}

const validacion = (mensaje: string) =>
  HttpResponse.json({ error: { codigo: "VALIDACION", mensaje, reintentable: false } }, { status: 422 });

export const manejadoresRegistro = [
  http.get("*/v1/yo/registro", ({ request }) => negar(request) ?? HttpResponse.json(vista())),

  http.put("*/v1/yo/registro", async ({ request }) => {
    const negado = negar(request);
    if (negado) return negado;
    const entrada = (await request.json()) as RegistroEntrada;
    const nombre = (entrada.nombre ?? "").trim();
    if (nombre.length < 2 || nombre.length > 80 || /@|\d/.test(nombre)) return validacion("Revisa el campo nombre.");
    if (entrada.autoriza && entrada.version_texto !== estado.texto.version) {
      return validacion("El texto de la autorización cambió. Léelo de nuevo y vuelve a autorizar.");
    }
    const actual = vista();
    const ahora = new Date().toISOString();
    if (entrada.autoriza && !actual.autoriza) constanciaMock.push({ acepta: true, version_texto: estado.texto.version, creado: ahora });
    if (!entrada.autoriza && actual.autoriza) constanciaMock.push({ acepta: false, version_texto: estado.texto.version, creado: ahora });
    completoEn = entrada.autoriza ? (completoEn ?? ahora) : null;
    estado = { ...estado, nombre, entidad: entrada.entidad ?? null, canal: entrada.canal ?? null };
    return HttpResponse.json(vista());
  }),

  http.post("*/v1/yo/registro/retirar", ({ request }) => {
    const negado = negar(request);
    if (negado) return negado;
    if (vista().autoriza) {
      constanciaMock.push({ acepta: false, version_texto: estado.texto.version, creado: new Date().toISOString() });
    }
    completoEn = null;
    return HttpResponse.json(vista());
  }),
];

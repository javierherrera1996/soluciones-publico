// Servidor falso del sprint 1 (SPEC §1 y contratos/README.md): responde con los ejemplos de contratos/ejemplos/.
// El rol sale del token de la sesión simulada, igual que la API lo saca del token de Supabase.
import { http, HttpResponse } from "msw";
import caso from "../../contratos/ejemplos/caso.json";
import demoSesion from "../../contratos/ejemplos/demo_sesion.json";
import noAutenticado from "../../contratos/ejemplos/error.no_autenticado.json";
import sinPermiso from "../../contratos/ejemplos/error.sin_permiso.json";
import estadoJuego from "../../contratos/ejemplos/estado_juego.json";
import listaUsuarios from "../../contratos/ejemplos/lista_usuarios.json";
import respuestaCreada from "../../contratos/ejemplos/respuesta_creada.json";
import salud from "../../contratos/ejemplos/salud.json";
import yoAdmin from "../../contratos/ejemplos/yo.admin.json";
import yoUsuario from "../../contratos/ejemplos/yo.json";
import type { Rol } from "../src/lib/tipos";
import { rolDeTokenSimulado } from "../src/sesion/fuentes";
import { manejadoresConfianza } from "./confianza";
import { manejadoresDocumentos } from "./documentos";
import { manejadoresJuegosIA } from "./juegos_ia";
import { manejadoresJuegos } from "./juegos";
import { manejadoresPreguntas } from "./preguntas";
import { manejadoresNotificaciones } from "./notificaciones";
import { manejadoresImpacto } from "./impacto";
import { manejadoresGamificacion } from "../src/gamificacion/mocks";
import { manejadoresPanel } from "../src/panel/mocks";
import { manejadoresSesion } from "./sesion";
import { manejadoresChat } from "./chat";
import { manejadoresRegistro } from "./registro";
import { manejadoresUsoIa } from "./uso_ia";

function rolDe(request: Request): Rol | null {
  const cabecera = request.headers.get("Authorization") ?? "";
  return rolDeTokenSimulado(cabecera.replace(/^Bearer\s+/i, ""));
}

/** 401 sin sesión, 403 si el rol no alcanza (SPEC §14, permisos); undefined si puede seguir. */
function negar(request: Request, roles: Rol[]): Response | undefined {
  const rol = rolDe(request);
  if (!rol) return HttpResponse.json(noAutenticado, { status: 401 });
  if (!roles.includes(rol)) return HttpResponse.json(sinPermiso, { status: 403 });
  return undefined;
}

export const manejadores = [
  http.get("*/salud", () => HttpResponse.json(salud)),

  http.post("*/v1/demo/sesion", () => HttpResponse.json(demoSesion)),

  http.get("*/v1/yo", ({ request }) => {
    return negar(request, ["usuario", "admin"]) ?? HttpResponse.json(rolDe(request) === "admin" ? yoAdmin : yoUsuario);
  }),

  http.get("*/v1/casos/siguiente", ({ request }) => negar(request, ["usuario"]) ?? HttpResponse.json(caso)),

  http.post("*/v1/respuestas", ({ request }) => {
    return negar(request, ["usuario"]) ?? HttpResponse.json(respuestaCreada, { status: 201 });
  }),

  http.post("*/v1/respuestas/:respuestaId/autoevaluacion", ({ request }) => {
    return negar(request, ["usuario"]) ?? HttpResponse.json(estadoJuego);
  }),

  http.get("*/v1/juego", ({ request }) => negar(request, ["usuario"]) ?? HttpResponse.json(estadoJuego)),

  http.get("*/v1/admin/usuarios", ({ request }) => {
    const negado = negar(request, ["admin"]);
    if (negado) return negado;
    const url = new URL(request.url);
    const rol = url.searchParams.get("rol");
    const q = (url.searchParams.get("q") ?? "").trim().toLocaleLowerCase("es-CO");
    const usuarios = listaUsuarios.usuarios.filter(
      ({ perfil }) =>
        (!rol || perfil.rol === rol) &&
        (!q || `${perfil.nombre ?? ""} ${perfil.correo}`.toLocaleLowerCase("es-CO").includes(q)),
    );
    return HttpResponse.json({ ...listaUsuarios, usuarios });
  }),

  http.patch("*/v1/admin/usuarios/:id", async ({ request, params }) => {
    const negado = negar(request, ["admin"]);
    if (negado) return negado;
    // Un admin no cambia su propio rol (SPEC §5.1).
    if (params.id === yoAdmin.perfil.id) return HttpResponse.json(sinPermiso, { status: 403 });
    const { rol } = (await request.json()) as { rol: Rol };
    const persona = listaUsuarios.usuarios.find((u) => u.perfil.id === params.id)?.perfil ?? yoUsuario.perfil;
    return HttpResponse.json({ ...persona, rol });
  }),
  ...manejadoresDocumentos,
  ...manejadoresPreguntas,
  ...manejadoresNotificaciones,
  ...manejadoresSesion,
  ...manejadoresConfianza,
  ...manejadoresJuegosIA,
  ...manejadoresImpacto,
  ...manejadoresJuegos,
  ...manejadoresGamificacion,
  ...manejadoresPanel,
  ...manejadoresChat,
  ...manejadoresRegistro,
  ...manejadoresUsoIa,
];

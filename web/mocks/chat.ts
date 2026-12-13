// Servidor falso del chat de escenarios: responde con contratos/ejemplos/chat_respuesta*.json. Solo el rol usuario.
// Como la API, rechaza correos, teléfonos y cédulas, y avisa que el Manual no cubre lo que no reconoce.
import { http, HttpResponse } from "msw";
import respuesta from "../../contratos/ejemplos/chat_respuesta.json";
import sinManual from "../../contratos/ejemplos/chat_respuesta.sin_manual.json";
import noAutenticado from "../../contratos/ejemplos/error.no_autenticado.json";
import sinPermiso from "../../contratos/ejemplos/error.sin_permiso.json";
import type { MensajeChat } from "../src/chat/tipos";
import { rolDeTokenSimulado } from "../src/sesion/fuentes";

const DATO_PERSONAL = /[\w.+-]+@[\w-]+\.[\w.-]+|\b3\d{2}[\s.-]?\d{3}[\s.-]?\d{4}\b|\b\d{1,3}(?:\.\d{3}){2,3}\b|\b\d{7,10}\b/;

export const manejadoresChat = [
  http.post("*/v1/chat", async ({ request }) => {
    const rol = rolDeTokenSimulado((request.headers.get("Authorization") ?? "").replace(/^Bearer\s+/i, ""));
    if (!rol) return HttpResponse.json(noAutenticado, { status: 401 });
    if (rol !== "usuario") return HttpResponse.json(sinPermiso, { status: 403 });
    const { mensajes } = (await request.json()) as { mensajes: MensajeChat[] };
    if (mensajes.some((m) => DATO_PERSONAL.test(m.texto))) {
      return HttpResponse.json(
        {
          error: {
            codigo: "VALIDACION",
            mensaje:
              "Parece que tu mensaje trae un dato personal. Aquí no escribas datos personales, ni siquiera inventados: cuenta la situación sin ellos y vuelve a enviar.",
            reintentable: false,
          },
        },
        { status: 422 },
      );
    }
    const pregunta = mensajes[mensajes.length - 1]?.texto.toLowerCase() ?? "";
    return HttpResponse.json(/sord|intérprete|interprete|señas/.test(pregunta) ? respuesta : sinManual);
  }),
];

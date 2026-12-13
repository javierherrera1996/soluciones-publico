// /chat: «Pregúntale a la IA». El servidor público cuenta una situación de atención y la IA responde con pasos
// cortos y citas del Manual (POST /v1/chat). La conversación vive solo en memoria: no se guarda en ningún lado.
import { useMutation } from "@tanstack/react-query";
import { useEffect, useId, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Boton } from "../componentes/Boton";
import { Pill } from "../componentes/Pill";
import { ErrorApi } from "../lib/api";
import { useSesion } from "../sesion/sesion";
import { AVISO, EJEMPLOS, historialParaEnviar, MAX_TEXTO } from "../chat/chat";
import type { MensajeChat, MensajeEnPantalla, RespuestaChat } from "../chat/tipos";
import { AccionesMensaje } from "../chat/AccionesMensaje";
import { Pensando } from "../chat/Pensando";
import { RespuestaConCitas } from "../chat/RespuestaConCitas";
import { marcarConsejo } from "../componentes/consejos/consejos";
import "../chat/chat.css";
import "./paginas.css";

const TITULOS_ERROR: Partial<Record<string, string>> = {
  NO_DISPONIBLE: "La IA no está disponible",
  LIMITE: "Por hoy llegaste al máximo",
  LLM_NO_DISPONIBLE: "La IA tardó demasiado",
  SALIDA_INVALIDA: "La IA no pudo responder",
  SIN_CONEXION: "Sin conexión",
  VALIDACION: "Revisa tu mensaje",
};

function useEnviarChat() {
  const { api } = useSesion();
  return useMutation({
    mutationFn: async (mensajes: MensajeChat[]) => {
      const r = await api.post<RespuestaChat>("/v1/chat", { mensajes });
      if (typeof r?.texto !== "string" || !Array.isArray(r.citas)) {
        throw new Error("La respuesta del servidor no tiene el formato esperado. Intenta de nuevo.");
      }
      return r;
    },
  });
}

function Burbuja({ mensaje }: { mensaje: MensajeEnPantalla }) {
  const deLaIA = mensaje.rol === "asistente";
  return (
    <li className={`chat-burbuja chat-burbuja--${deLaIA ? "ia" : "persona"}`}>
      <p className="chat-autor">{deLaIA ? "IA" : "Tú"}</p>
      {deLaIA ? (
        <>
          <RespuestaConCitas texto={mensaje.texto} citas={mensaje.citas ?? []} />
          <AccionesMensaje texto={mensaje.texto} />
        </>
      ) : (
        <p className="chat-texto">{mensaje.texto}</p>
      )}
    </li>
  );
}

export function Chat() {
  const [mensajes, setMensajes] = useState<MensajeEnPantalla[]>([]);
  const [borrador, setBorrador] = useState("");
  const enviar = useEnviarChat();
  const { perfil } = useSesion();
  const idCampo = useId();
  const final = useRef<HTMLDivElement>(null);
  const campo = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    final.current?.scrollIntoView?.({ block: "end", behavior: "smooth" });
  }, [mensajes.length, enviar.isPending, enviar.isError]);

  function pedir(conversacion: MensajeEnPantalla[]) {
    enviar.mutate(historialParaEnviar(conversacion), {
      onSuccess: (r) => {
        setMensajes([...conversacion, { rol: "asistente", texto: r.texto, citas: r.citas }]);
        marcarConsejo(perfil?.id, "preguntar_ia");
      },
      onError: (e) => {
        // Si el texto trae un dato personal, la pregunta vuelve al campo para corregirla.
        if (e instanceof ErrorApi && e.codigo === "VALIDACION") {
          setMensajes(conversacion.slice(0, -1));
          setBorrador(conversacion[conversacion.length - 1]?.texto ?? "");
          campo.current?.focus();
        }
      },
    });
  }

  function preguntar(texto: string) {
    const limpio = texto.trim();
    if (!limpio || enviar.isPending) return;
    const conversacion: MensajeEnPantalla[] = [...mensajes, { rol: "usuario", texto: limpio }];
    setMensajes(conversacion);
    setBorrador("");
    pedir(conversacion);
  }

  function alEnviar(evento: FormEvent) {
    evento.preventDefault();
    preguntar(borrador);
  }

  function alTeclear(evento: KeyboardEvent<HTMLTextAreaElement>) {
    if (evento.key === "Enter" && !evento.shiftKey && !evento.nativeEvent.isComposing) {
      evento.preventDefault();
      preguntar(borrador);
    }
  }

  function nueva() {
    enviar.reset();
    setMensajes([]);
    setBorrador("");
    campo.current?.focus();
  }

  const error = enviar.isError ? enviar.error : null;
  const codigo = error instanceof ErrorApi ? error.codigo : "INESPERADO";
  const puedeReintentar =
    error !== null && codigo !== "VALIDACION" && (!(error instanceof ErrorApi) || error.reintentable);
  const ultimaEsPregunta = mensajes[mensajes.length - 1]?.rol === "usuario";

  return (
    <div className="pagina chat">
      <header className="chat-encabezado">
        <h1>Pregúntale a la IA</h1>
        <p className="secundario">
          Cuéntale una situación de atención y te responde con pasos cortos, basados en el Manual de Servicio a la
          Ciudadanía.
        </p>
      </header>

      {mensajes.length === 0 && (
        <section className="chat-ejemplos" aria-labelledby={`${idCampo}-ejemplos`}>
          <h2 id={`${idCampo}-ejemplos`}>Para empezar, toca un ejemplo</h2>
          <ul>
            {EJEMPLOS.map((e) => (
              <li key={e.dimension}>
                <button type="button" className="chat-ejemplo" onClick={() => preguntar(e.texto)}>
                  <Pill color={e.color}>{e.dimension}</Pill>
                  <span>{e.texto}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {mensajes.length > 0 && (
        <ol className="chat-mensajes" aria-label="Conversación" aria-live="polite">
          {mensajes.map((m, i) => (
            <Burbuja key={i} mensaje={m} />
          ))}
          {enviar.isPending && (
            <li className="chat-burbuja chat-burbuja--ia chat-escribiendo">
              <p className="chat-autor">IA</p>
              <Pensando />
            </li>
          )}
        </ol>
      )}

      {error && (
        <div className="chat-error" role="alert">
          <p className="chat-error-titulo">{TITULOS_ERROR[codigo] ?? "Algo salió mal"}</p>
          <p>{error.message}</p>
          {puedeReintentar && ultimaEsPregunta && (
            <Boton variante="secundario" onClick={() => pedir(mensajes)}>
              Intentar de nuevo
            </Boton>
          )}
        </div>
      )}
      <div ref={final} />

      <form className="chat-formulario" onSubmit={alEnviar}>
        <label htmlFor={idCampo}>Tu pregunta</label>
        <textarea
          id={idCampo}
          ref={campo}
          rows={3}
          maxLength={MAX_TEXTO}
          value={borrador}
          placeholder="Ej.: llega una persona mayor sin cita y el sistema está caído…"
          onChange={(e) => setBorrador(e.target.value)}
          onKeyDown={alTeclear}
        />
        <div className="chat-formulario-pie">
          <span className="secundario">
            {borrador.length} / {MAX_TEXTO}
          </span>
          <div className="chat-botones">
            {mensajes.length > 0 && (
              <Boton variante="secundario" onClick={nueva} disabled={enviar.isPending}>
                Nueva conversación
              </Boton>
            )}
            <Boton type="submit" disabled={!borrador.trim() || enviar.isPending}>
              Enviar
            </Boton>
          </div>
        </div>
        <p className="chat-aviso">{AVISO}</p>
      </form>
    </div>
  );
}

import { useId, useRef, useState, type FormEvent } from "react";
import { Boton } from "../componentes/Boton";
import { Pill } from "../componentes/Pill";
import { Tarjeta } from "../componentes/Tarjeta";
import { MENSAJE_INESPERADO } from "../lib/api";
import { useEnviarRespuesta } from "./consultas";
import { EncabezadoPaso } from "./piezas";
import { CONOCIMIENTO, LO_QUE_SE_EVALUA, PRISA, formatoNumero, fraseCanal, nombreCanal } from "./textos";
import type { Caso, RespuestaCreada } from "./tipos";
import { MAX_RESPUESTA, validarRespuesta } from "./validar";
import "./practica.css";

type Props = {
  caso: Caso;
  alEnviar: (texto: string, creada: RespuestaCreada) => void;
  alSalir: () => void;
};

/** 02 · Reto, versión de texto: lo que dice el ciudadano y un campo para responder (POST /v1/respuestas). */
export function PasoReto({ caso, alEnviar, alSalir }: Props) {
  const enviar = useEnviarRespuesta();
  const [texto, setTexto] = useState("");
  const [errorCampo, setErrorCampo] = useState<string | null>(null);
  const campoRef = useRef<HTMLTextAreaElement>(null);
  const id = useId();
  const ids = { campo: `${id}-campo`, ayuda: `${id}-ayuda`, contador: `${id}-contador`, error: `${id}-error` };

  const animo = caso.perfil?.animo;
  const prisa = caso.perfil?.prisa;
  const conocimiento = caso.perfil?.conocimiento_tramite;

  function alEnviarFormulario(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    if (enviar.isPending) return;
    const error = validarRespuesta(texto);
    setErrorCampo(error);
    if (error) {
      campoRef.current?.focus();
      return;
    }
    const limpio = texto.trim();
    enviar.mutate({ caso_id: caso.id, texto: limpio }, { onSuccess: (creada) => alEnviar(limpio, creada) });
  }

  return (
    <div className="paso">
      <EncabezadoPaso paso={1} nombrePaso="responde" titulo={caso.titulo} alSalir={alSalir} />

      <div className="reto">
        <div className="reto-chat">
          <figure className="burbuja">
            <figcaption>
              <span>Ciudadano · {fraseCanal(caso.canal)}</span>
              {animo && <Pill color="naranja">Ánimo: {animo}</Pill>}
            </figcaption>
            <blockquote>
              <p>{caso.enunciado}</p>
            </blockquote>
          </figure>

          <form className="campo" onSubmit={alEnviarFormulario} noValidate aria-busy={enviar.isPending}>
            <label htmlFor={ids.campo}>Tu respuesta</label>
            <p id={ids.ayuda} className="secundario">
              Respóndele como lo harías en tu puesto.
            </p>
            <textarea
              id={ids.campo}
              ref={campoRef}
              value={texto}
              onChange={(e) => {
                setTexto(e.target.value);
                if (errorCampo) setErrorCampo(null);
              }}
              placeholder="Escribe tu respuesta…"
              rows={6}
              maxLength={MAX_RESPUESTA}
              readOnly={enviar.isPending}
              aria-invalid={errorCampo ? true : undefined}
              aria-describedby={[ids.ayuda, ids.contador, errorCampo && ids.error].filter(Boolean).join(" ")}
            />
            <p id={ids.contador} className="campo-contador">
              {formatoNumero(texto.length)} / {formatoNumero(MAX_RESPUESTA)} caracteres
            </p>
            {errorCampo && (
              <p id={ids.error} className="aviso" role="alert">
                {errorCampo}
              </p>
            )}
            {enviar.isError && (
              <div className="aviso" role="alert">
                <strong>No pudimos enviar tu respuesta.</strong>{" "}
                {enviar.error instanceof Error ? enviar.error.message : MENSAJE_INESPERADO}
              </div>
            )}
            <Boton type="submit" disabled={enviar.isPending}>
              {enviar.isPending ? "Enviando…" : "Enviar"}
            </Boton>
          </form>
        </div>

        <aside className="reto-lateral" aria-label="Sobre el reto">
          <Tarjeta aria-labelledby={`${id}-caso`}>
            <h2 id={`${id}-caso`}>El caso</h2>
            <dl className="caso-datos">
              <dt>Canal</dt>
              <dd>{nombreCanal(caso.canal)}</dd>
              {animo && (
                <>
                  <dt>Ánimo</dt>
                  <dd>{animo}</dd>
                </>
              )}
              {prisa && (
                <>
                  <dt>Prisa</dt>
                  <dd>{PRISA[prisa] ?? prisa}</dd>
                </>
              )}
              {conocimiento && (
                <>
                  <dt>Conoce el trámite</dt>
                  <dd>{CONOCIMIENTO[conocimiento] ?? conocimiento}</dd>
                </>
              )}
            </dl>
          </Tarjeta>
          <Tarjeta aria-labelledby={`${id}-evalua`}>
            <h2 id={`${id}-evalua`}>Lo que se evalúa</h2>
            <ul className="lista-criterios">
              {LO_QUE_SE_EVALUA.map((c) => (
                <li key={c.id}>
                  <strong>{c.nombre}</strong>
                  <span className="secundario">{c.pista}</span>
                </li>
              ))}
            </ul>
          </Tarjeta>
        </aside>
      </div>
    </div>
  );
}

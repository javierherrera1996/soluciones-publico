import { useId, useRef, useState } from "react";
import { referenciaCita } from "./chat";
import type { CitaChat } from "./tipos";
import "./respuesta-citas.css";

/**
 * Respuesta con citas («Cited Answer»): el texto de la IA y, debajo, chips numerados [1] [2] que llevan a la tarjeta
 * de la cita al pie (texto del Manual y su sección). El chip mueve el foco a la tarjeta y la resalta.
 */
export function RespuestaConCitas({ texto, citas }: { texto: string; citas: CitaChat[] }) {
  const base = useId();
  const tarjetas = useRef<(HTMLLIElement | null)[]>([]);
  const [activa, setActiva] = useState<number | null>(null);

  function abrir(i: number) {
    setActiva(i);
    const tarjeta = tarjetas.current[i];
    tarjeta?.scrollIntoView?.({ block: "nearest", behavior: "smooth" });
    tarjeta?.focus();
  }

  return (
    <>
      <p className="chat-texto">{texto}</p>
      {citas.length > 0 && (
        <>
          <div className="citas-chips" role="group" aria-label="Fuentes del Manual">
            <span className="citas-chips-rotulo" aria-hidden="true">
              Fuentes
            </span>
            {citas.map((c, i) => (
              <button
                key={`${c.entrada}-${i}`}
                type="button"
                className={activa === i ? "cita-chip cita-chip--activa" : "cita-chip"}
                aria-controls={`${base}-cita-${i}`}
                aria-label={`Ver la cita ${i + 1}: capítulo ${c.capitulo}, página ${c.pagina}`}
                onClick={() => abrir(i)}
              >
                [{i + 1}]
              </button>
            ))}
          </div>
          <div className="chat-citas">
            <p className="chat-citas-titulo">Lo dice el Manual</p>
            <ol className="citas-tarjetas" aria-label="Citas del Manual">
              {citas.map((c, i) => (
                <li
                  key={`${c.entrada}-${i}`}
                  id={`${base}-cita-${i}`}
                  ref={(el) => {
                    tarjetas.current[i] = el;
                  }}
                  tabIndex={-1}
                  className={activa === i ? "cita-tarjeta cita-tarjeta--activa" : "cita-tarjeta"}
                >
                  <span className="cita-numero" aria-hidden="true">
                    {i + 1}
                  </span>
                  <div>
                    <blockquote>«{c.texto}»</blockquote>
                    <p className="secundario">{referenciaCita(c.capitulo, c.pagina)}</p>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </>
      )}
    </>
  );
}

import { useState } from "react";
import { Boton } from "../componentes/Boton";
import { clases } from "../componentes/clases";
import { Tarjeta } from "../componentes/Tarjeta";
import { useEncuesta, useResponderEncuesta } from "./consultas";
import type { ItemEncuesta } from "./tipos";
import "./gamificacion.css";

const ETIQUETAS = ["Nada de acuerdo", "", "", "", "Muy de acuerdo"];

/**
 * Encuesta corta de satisfacción laboral (3 ítems de 1 a 5). Voluntaria: cada pregunta se puede saltar y toda la
 * encuesta se puede dejar para después. Sale tras la primera sesión y luego cada 4 semanas (lo decide la API).
 */
export function EncuestaSatisfaccion({ flotante = false }: { flotante?: boolean }) {
  const encuesta = useEncuesta();
  const responder = useResponderEncuesta();
  const [valores, setValores] = useState<Partial<Record<ItemEncuesta["id"], number>>>({});
  const [gracias, setGracias] = useState(false);

  if (gracias) {
    return (
      <Tarjeta tono="verde" className={clases("encuesta", flotante && "encuesta-flotante")} role="status">
        <strong>¡Gracias!</strong>
        <p className="secundario">Tu respuesta solo se ve sumada con la de 10 personas o más.</p>
        {flotante && (
          <Boton variante="secundario" onClick={() => setGracias(false)}>
            Cerrar
          </Boton>
        )}
      </Tarjeta>
    );
  }
  if (!encuesta.data?.pendiente) return null;
  const algo = Object.keys(valores).length > 0;
  const enviar = (omitida: boolean) =>
    responder.mutate(omitida ? { omitida: true } : valores, { onSuccess: () => setGracias(!omitida) });

  return (
    <Tarjeta tono="azul" className={clases("encuesta", flotante && "encuesta-flotante")} aria-labelledby="titulo-encuesta">
      <h2 id="titulo-encuesta">¿Cómo te sientes en tu trabajo?</h2>
      <p className="secundario">
        Tres preguntas, opcional. Puedes saltar las que quieras. Nadie ve tu respuesta sola y no sirve para evaluarte.
      </p>
      {encuesta.data.items.map((item) => (
        <fieldset key={item.id} className="encuesta-item">
          <legend>{item.texto}</legend>
          <div className="encuesta-escala">
            {[1, 2, 3, 4, 5].map((n) => (
              <label key={n} className={clases("encuesta-opcion", valores[item.id] === n && "encuesta-opcion-elegida")}>
                <input
                  type="radio"
                  name={`encuesta-${item.id}`}
                  value={n}
                  checked={valores[item.id] === n}
                  onChange={() => setValores((v) => ({ ...v, [item.id]: n }))}
                />
                <span>{n}</span>
                {ETIQUETAS[n - 1] && <small>{ETIQUETAS[n - 1]}</small>}
              </label>
            ))}
          </div>
        </fieldset>
      ))}
      {responder.isError && <p role="alert">No pudimos guardar tu respuesta. {responder.error.message}</p>}
      <div className="encuesta-acciones">
        <Boton onClick={() => enviar(false)} disabled={!algo || responder.isPending}>
          Enviar
        </Boton>
        <Boton variante="secundario" onClick={() => enviar(true)} disabled={responder.isPending}>
          Ahora no
        </Boton>
      </div>
    </Tarjeta>
  );
}

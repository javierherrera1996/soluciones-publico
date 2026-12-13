import { useState } from "react";
import { guardarSonidos, reproducir, sonidosActivados } from "./sonidos";
import "../componentes/componentes.css";

const OPCIONES: Array<{ valor: boolean; icono: string; texto: string }> = [
  { valor: true, icono: "🔊", texto: "Sí" },
  { valor: false, icono: "🔇", texto: "No" },
];

/** «Sonidos: sí/no», con el mismo estilo que el selector de Apariencia. Al activarlos suena un acierto de muestra. */
export function ControlSonidos() {
  const [activados, setActivados] = useState<boolean>(sonidosActivados);

  function elegir(valor: boolean) {
    setActivados(valor);
    guardarSonidos(valor);
    if (valor) reproducir("acierto");
  }

  return (
    <fieldset className="selector-tema">
      <legend>Sonidos</legend>
      <div className="selector-tema-opciones">
        {OPCIONES.map((o) => (
          <label key={o.texto} className="selector-tema-opcion">
            <input
              type="radio"
              name="sonidos"
              value={o.valor ? "si" : "no"}
              checked={activados === o.valor}
              onChange={() => elegir(o.valor)}
            />
            <span aria-hidden="true">{o.icono}</span>
            <span>{o.texto}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

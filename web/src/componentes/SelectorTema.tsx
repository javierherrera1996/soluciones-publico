import { useState } from "react";
import { guardarPreferencia, leerPreferencia, type PreferenciaTema } from "./tema";
import "./componentes.css";

const OPCIONES: Array<{ valor: PreferenciaTema; icono: string; texto: string }> = [
  { valor: "sistema", icono: "📱", texto: "Como el dispositivo" },
  { valor: "claro", icono: "☀️", texto: "Claro" },
  { valor: "oscuro", icono: "🌙", texto: "Oscuro" },
];

/** Apariencia: claro, oscuro o la del dispositivo. Botones de radio nativos, con texto e icono (el color no va solo). */
export function SelectorTema() {
  const [preferencia, setPreferencia] = useState<PreferenciaTema>(leerPreferencia);

  function elegir(valor: PreferenciaTema) {
    setPreferencia(valor);
    guardarPreferencia(valor);
  }

  return (
    <fieldset className="selector-tema">
      <legend>Apariencia</legend>
      <div className="selector-tema-opciones">
        {OPCIONES.map((o) => (
          <label key={o.valor} className="selector-tema-opcion">
            <input
              type="radio"
              name="tema"
              value={o.valor}
              checked={preferencia === o.valor}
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

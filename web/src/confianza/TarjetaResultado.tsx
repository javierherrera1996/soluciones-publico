// Un resultado de un juego: fichas ganadas (con un contador que sube), con quién se jugó y qué pasó.
import { Tarjeta } from "../componentes/Tarjeta";
import { ContadorAnimado, PillContraparte } from "./piezas";
import { NOMBRE_RONDA } from "./reglas";
import type { ResultadoConfianza } from "./tipos";

export function TarjetaResultado({ resultado, conRonda = false }: { resultado: ResultadoConfianza; conRonda?: boolean }) {
  return (
    <Tarjeta como="article" className="resultado" aria-label={`${resultado.nombre}: ${resultado.fichas} fichas`}>
      <div className="resultado-cabeza">
        <h3>
          {resultado.nombre}
          {conRonda && <span className="secundario"> · {NOMBRE_RONDA[resultado.ronda]}</span>}
        </h3>
        <PillContraparte contraparte={resultado.contraparte} />
      </div>
      <p className="resultado-fichas">
        <span className="ficha ficha-grande" aria-hidden="true" />
        <span className="resultado-numero">
          <ContadorAnimado valor={resultado.fichas} />
        </span>
        <span>{resultado.fichas === 1 ? "ficha" : "fichas"}</span>
      </p>
      <p>{resultado.explicacion}</p>
    </Tarjeta>
  );
}

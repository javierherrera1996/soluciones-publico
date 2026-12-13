// Consentimiento antes del primer juego (HAC-35). El texto lo manda la API con su versión: aquí solo se pinta.
import { Link } from "react-router";
import { Boton } from "../componentes/Boton";
import { Tarjeta } from "../componentes/Tarjeta";
import type { TextoConsentimiento } from "./tipos";

type Props = {
  texto: TextoConsentimiento;
  alAceptar: () => void;
  aceptando: boolean;
  error?: string | null;
};

export function Consentimiento({ texto, alAceptar, aceptando, error }: Props) {
  return (
    <Tarjeta className="consentimiento" aria-labelledby="consentimiento-titulo">
      <h2 id="consentimiento-titulo">{texto.titulo}</h2>
      <p>{texto.introduccion}</p>
      <ul className="consentimiento-puntos">
        {texto.puntos.map((punto) => (
          <li key={punto.titulo}>
            <strong>{punto.titulo}</strong>
            <span>{punto.texto}</span>
          </li>
        ))}
      </ul>
      <p className="secundario">{texto.cuando}</p>
      {error && (
        <p className="aviso-error" role="alert">
          {error}
        </p>
      )}
      <div className="consentimiento-acciones">
        <Boton onClick={alAceptar} disabled={aceptando}>
          {aceptando ? "Guardando…" : "Acepto, quiero jugar"}
        </Boton>
        <Link to="/inicio" className="boton boton-secundario">
          <span>Ahora no</span>
        </Link>
      </div>
    </Tarjeta>
  );
}

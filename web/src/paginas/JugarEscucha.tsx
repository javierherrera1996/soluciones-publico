import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { Boton } from "../componentes/Boton";
import { Pill } from "../componentes/Pill";
import { Tarjeta } from "../componentes/Tarjeta";
import { EscenaSonora } from "../pregunta/EscenaSonora";
import llamadas from "../pregunta/llamadas.json";
import "../juegos/juegos.css";
import "../pregunta/escucha.css";

export function JugarEscucha() {
  const [paso, setPaso] = useState(0);
  const [primera, setPrimera] = useState<number | null>(null);
  const [segunda, setSegunda] = useState<number | null>(null);
  const [aciertos, setAciertos] = useState(0);
  const foco = useRef<HTMLHeadingElement>(null);
  const escena = llamadas[paso];
  const primerAcierto = primera !== null && primera === escena?.correcta;
  const rama = primerAcierto ? "continua" : "repara";
  const turno = primera === null ? escena : escena?.[rama];
  const terminado = segunda !== null;

  useEffect(() => { foco.current?.focus(); }, [paso, primera, segunda]);

  function responder(indice: number) {
    if (!turno || terminado) return;
    if (indice === turno.correcta) setAciertos((total) => total + 1);
    if (primera === null) setPrimera(indice);
    else setSegunda(indice);
  }

  function avanzar() {
    setPrimera(null);
    setSegunda(null);
    setPaso((actual) => actual + 1);
  }

  return (
    <div className="juego-pantalla juego-escucha">
      <header className="juego-encabezado">
        <h1>Escucha y decide</h1>
        <p className="secundario">Cada atención tiene dos turnos. Tu primera respuesta cambia lo que escuchas después.</p>
      </header>
      {escena && turno ? (
        <>
          <Tarjeta tono="morado" className="escucha-tarjeta">
            <div className="escucha-etiquetas">
              <Pill color="morado">{escena.dimension}</Pill>
              <span>Escena {paso + 1} de {llamadas.length}</span>
            </div>
            <h2>{escena.titulo}</h2>
            {!terminado && (
              <>
                <strong>{primera === null ? "Turno 1 de 2 · La situación" : "Turno 2 de 2 · La reacción"}</strong>
                <EscenaSonora
                  key={primera === null ? escena.id : `${escena.id}-${rama}`}
                  archivo={primera === null ? escena.id : undefined}
                  transcripcion={turno.transcripcion}
                />
              </>
            )}
          </Tarjeta>
          {!terminado ? (
            <>
              {primera !== null && (
                <p className="escucha-respuesta-previa"><strong>Dijiste:</strong> {escena.opciones[primera]}</p>
              )}
              <h2 ref={foco} tabIndex={-1} className="juego-foco">{turno.pregunta}</h2>
              <div className="juego-opciones">
                {turno.opciones.map((opcion, indice) => (
                  <button key={opcion} type="button" className="respuesta-boton" onClick={() => responder(indice)}>
                    {opcion}
                  </button>
                ))}
              </div>
            </>
          ) : (
            <>
              <Tarjeta tono={segunda === turno.correcta ? "verde" : "azul"} className="escucha-tarjeta">
                <h2 ref={foco} tabIndex={-1} className="juego-foco">
                  {segunda === turno.correcta ? "¡Buena decisión!" : "Así puedes cerrar la atención"}
                </h2>
                <dl className="escucha-revision">
                  <div>
                    <dt>{primerAcierto ? "Primer turno · Bien encaminado" : "Primer turno · Otra forma de empezar"}</dt>
                    <dd>{escena.opciones[escena.correcta]}</dd>
                  </div>
                  <div>
                    <dt>{segunda === turno.correcta ? "Segundo turno · Buena decisión" : "Segundo turno · Otra forma de responder"}</dt>
                    <dd>{turno.opciones[turno.correcta]}</dd>
                  </div>
                </dl>
                <EscenaSonora key={`${escena.id}-respuesta`} archivo={`${escena.id}-respuesta`} transcripcion={escena.ejemplo} />
              </Tarjeta>
              <div className="juego-pie">
                <Boton onClick={avanzar}>{paso + 1 === llamadas.length ? "Ver resultado" : "Siguiente escena"}</Boton>
              </div>
            </>
          )}
        </>
      ) : (
        <Tarjeta tono="verde" className="escucha-tarjeta">
          <h2 ref={foco} tabIndex={-1} className="juego-foco">Práctica completa</h2>
          <p>Acertaste {aciertos} de {llamadas.length * 2} decisiones.</p>
          <Link to="/jugar" className="sesion-enlace">Volver a los juegos</Link>
        </Tarjeta>
      )}
    </div>
  );
}

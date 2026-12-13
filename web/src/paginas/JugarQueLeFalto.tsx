import { useState } from "react";
import { Boton } from "../componentes/Boton";
import { Tarjeta } from "../componentes/Tarjeta";
import { useItemJuego, useResponderJuego } from "../juegos/consultas";
import {
  AccionesFinales,
  AvanceHabilidades,
  AvisoEnvio,
  AvisoRepetido,
  Burbuja,
  CanalCaso,
  CitaDelManual,
  EncabezadoJuego,
  EstadoCargaJuego,
  useParametrosJuego,
  vibrar,
} from "../juegos/piezas";
import type {
  JuegoQueLeFalto,
  Momento,
  OpcionCalificadaQueLeFalto,
  RespuestaQueLeFalto,
  ResultadoQueLeFalto,
} from "../juegos/tipos";
import { comprobarQueLeFalto, comprobarResultadoQueLeFalto } from "../juegos/validar";
import { useFocoAlMontar } from "../practica/piezas";
import "../juegos/juegos.css";

const NOMBRE = "¿Qué le faltó?";

/** /jugar/que-le-falto: la respuesta de un colega y lo que le faltó. */
export function JugarQueLeFalto() {
  const { habilidad, momento } = useParametrosJuego();
  const [ronda, setRonda] = useState(0);
  const consulta = useItemJuego("que_le_falto", habilidad, ronda, comprobarQueLeFalto);

  if (!consulta.data) {
    return (
      <div className="juego-pantalla">
        <EncabezadoJuego tipo="Juego rápido" juego={NOMBRE} titulo={NOMBRE} momento={momento} />
        <EstadoCargaJuego consulta={consulta} textoCargando="Buscando un caso…" momento={momento} />
      </div>
    );
  }
  return (
    <Partida
      key={`${ronda}-${consulta.data.id}`}
      juego={consulta.data}
      momento={momento}
      alJugarOtraVez={() => setRonda((r) => r + 1)}
    />
  );
}

type PropsPartida = { juego: JuegoQueLeFalto; momento: Momento | null; alJugarOtraVez: () => void };

function Partida({ juego, momento, alJugarOtraVez }: PropsPartida) {
  const [marcadas, setMarcadas] = useState<string[]>([]);
  const responder = useResponderJuego<RespuestaQueLeFalto, ResultadoQueLeFalto>("que_le_falto", comprobarResultadoQueLeFalto);
  const resultado = responder.data;

  const alternar = (id: string) =>
    setMarcadas((actuales) => (actuales.includes(id) ? actuales.filter((x) => x !== id) : [...actuales, id]));

  const revisar = () => {
    responder.mutate(
      { itemId: juego.id, cuerpo: { marcadas, momento } },
      { onSuccess: (r) => vibrar(r.perfecto) },
    );
  };

  return (
    <div className="juego-pantalla">
      <EncabezadoJuego tipo="Juego rápido" juego={NOMBRE} titulo={juego.titulo} momento={momento} ficticio={juego.ficticio}>
        <CanalCaso canal={juego.canal} />
      </EncabezadoJuego>

      <section className="chat" aria-label="Lo que escribió el ciudadano">
        <Burbuja de="ciudadano" cara="🙋">
          {juego.enunciado}
        </Burbuja>
      </section>

      <Tarjeta className="colega" aria-labelledby="colega-titulo">
        <h2 id="colega-titulo">Respuesta de tu colega</h2>
        <blockquote>{juego.respuesta_colega}</blockquote>
      </Tarjeta>

      {resultado ? (
        <Resultado resultado={resultado} momento={momento} alJugarOtraVez={alJugarOtraVez} />
      ) : (
        <>
          <section className="juego-encabezado" aria-labelledby="faltas-titulo">
            <h2 id="faltas-titulo">Toca lo que le faltó</h2>
            <p className="secundario">Puede faltar más de una cosa… o ninguna.</p>
            <div className="chips">
              {juego.opciones.map((o) => {
                const marcada = marcadas.includes(o.id);
                return (
                  <button
                    key={o.id}
                    type="button"
                    className="chip"
                    aria-pressed={marcada}
                    disabled={responder.isPending}
                    onClick={() => alternar(o.id)}
                  >
                    <span className="chip-marca" aria-hidden="true">
                      {marcada ? "✓ " : "+ "}
                    </span>
                    {o.texto}
                  </button>
                );
              })}
            </div>
          </section>
          <AvisoEnvio error={responder.error} />
          <div className="juego-pie">
            <Boton onClick={revisar} disabled={responder.isPending}>
              {responder.isPending ? "Revisando…" : "Revisar"}
            </Boton>
          </div>
        </>
      )}
    </div>
  );
}

/** ✓ Faltaba / ✗ Faltaba y no lo marcaste / ✗ Sí lo tenía / ✓ Sí lo tenía. */
export function estadoOpcion(o: Pick<OpcionCalificadaQueLeFalto, "falta" | "marcada">): string {
  if (o.falta) return o.marcada ? "Faltaba" : "Faltaba y no lo marcaste";
  return "Sí lo tenía";
}

function Resultado({
  resultado,
  momento,
  alJugarOtraVez,
}: {
  resultado: ResultadoQueLeFalto;
  momento: Momento | null;
  alJugarOtraVez: () => void;
}) {
  const tituloRef = useFocoAlMontar<HTMLHeadingElement>();
  return (
    <>
      <Tarjeta tono={resultado.perfecto ? "verde" : "naranja"} aria-labelledby="resultado-titulo">
        <h2 id="resultado-titulo" ref={tituloRef} tabIndex={-1} className="juego-foco">
          {resultado.perfecto ? "¡Perfecto! " : "Casi… "}
          {resultado.aciertos} de {resultado.total}
        </h2>
        <ul className="chips-resultado">
          {resultado.opciones.map((o) => (
            <li key={o.id} className={`chip-resultado ${o.acierto ? "chip-resultado-bien" : "chip-resultado-mal"}`}>
              <strong>{o.texto}</strong>
              <span className="chip-resultado-estado">
                <span aria-hidden="true">{o.acierto ? "✓ " : "✗ "}</span>
                <span className="sr-solo">{o.acierto ? "Bien: " : "Error: "}</span>
                {estadoOpcion(o)}
              </span>
            </li>
          ))}
        </ul>
      </Tarjeta>

      <Tarjeta aria-labelledby="porque-titulo">
        <h2 id="porque-titulo">Por qué</h2>
        <p>{resultado.explicacion}</p>
        <CitaDelManual fuentes={resultado.fuentes} />
      </Tarjeta>

      <Tarjeta tono="verde" aria-labelledby="mejorada-titulo">
        <h2 id="mejorada-titulo">Así queda completa</h2>
        <p>{resultado.respuesta_mejorada}</p>
      </Tarjeta>

      {resultado.repetido && <AvisoRepetido />}
      <AvanceHabilidades habilidades={resultado.habilidades} />
      <AccionesFinales momento={momento} alJugarOtraVez={alJugarOtraVez} />
    </>
  );
}

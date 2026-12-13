import { useState } from "react";
import { Boton } from "../componentes/Boton";
import { Pill } from "../componentes/Pill";
import { Tarjeta } from "../componentes/Tarjeta";
import { useItemJuego, useResponderJuego } from "../juegos/consultas";
import { moverPersona, numeroDe, tocarPersona } from "../juegos/logica";
import {
  AccionesFinales,
  AvanceHabilidades,
  AvisoEnvio,
  AvisoRepetido,
  CitaDelManual,
  EncabezadoJuego,
  EstadoCargaJuego,
  Marca,
  useParametrosJuego,
  vibrar,
} from "../juegos/piezas";
import type { JuegoLaFila, Momento, PersonaFila, RespuestaLaFila, ResultadoLaFila } from "../juegos/tipos";
import { comprobarLaFila, comprobarResultadoLaFila } from "../juegos/validar";
import { useFocoAlMontar } from "../practica/piezas";
import "../juegos/juegos.css";

const NOMBRE = "La fila";

/** Escena de web/public/preguntas (la misma de la pregunta i-fila-prioritaria). */
const BANNER = {
  url: "/preguntas/fila-prioritaria.webp",
  alt:
    "Una fila frente a una ventanilla de atención. En la fila esperan una mujer embarazada, un señor mayor con bastón, " +
    "una persona en silla de ruedas y un joven con audífonos que mira su celular. Detrás de la ventanilla, la servidora " +
    "levanta la mano para llamar al siguiente turno.",
};

/** /jugar/la-fila: ordenar la fila tocando a las personas. */
export function JugarLaFila() {
  const { habilidad, momento } = useParametrosJuego();
  const [ronda, setRonda] = useState(0);
  const consulta = useItemJuego("la_fila", habilidad, ronda, comprobarLaFila);

  if (!consulta.data) {
    return (
      <div className="juego-pantalla">
        <EncabezadoJuego tipo="Juego rápido" juego={NOMBRE} titulo={NOMBRE} momento={momento} />
        <EstadoCargaJuego consulta={consulta} textoCargando="Armando la fila…" momento={momento} />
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

function Banner() {
  return (
    <figure className="fila-banner">
      <img src={BANNER.url} alt={BANNER.alt} width={1200} height={670} />
      <figcaption>Imagen generada con IA</figcaption>
    </figure>
  );
}

type PropsPartida = { juego: JuegoLaFila; momento: Momento | null; alJugarOtraVez: () => void };

function Partida({ juego, momento, alJugarOtraVez }: PropsPartida) {
  const [orden, setOrden] = useState<string[]>([]);
  const responder = useResponderJuego<RespuestaLaFila, ResultadoLaFila>("la_fila", comprobarResultadoLaFila);
  const personas = [...juego.personas].sort((a, b) => a.llegada - b.llegada);
  const faltan = personas.length - orden.length;
  const resultado = responder.data;

  const revisar = () => {
    responder.mutate(
      { itemId: juego.id, cuerpo: { orden, momento } },
      { onSuccess: (r) => vibrar(r.aciertos === r.total) },
    );
  };

  return (
    <div className="juego-pantalla">
      <EncabezadoJuego tipo="Juego rápido" juego={NOMBRE} titulo={juego.titulo} momento={momento} ficticio={juego.ficticio} />
      <Banner />
      <p>{juego.contexto}</p>

      {resultado ? (
        <Resultado resultado={resultado} momento={momento} alJugarOtraVez={alJugarOtraVez} />
      ) : (
        <>
          <section className="juego-encabezado" aria-labelledby="fila-titulo">
            <h2 id="fila-titulo">Toca a las personas en el orden en que las atenderías</h2>
            <div className="fila-instrucciones">
              <p className="secundario">Están en orden de llegada. Tocar de nuevo a una persona le quita el número.</p>
              <button
                type="button"
                className="enlace fila-reiniciar"
                onClick={() => setOrden([])}
                disabled={orden.length === 0 || responder.isPending}
              >
                Empezar de nuevo
              </button>
            </div>
            <ul className="personas">
              {personas.map((p) => (
                <li key={p.id}>
                  <FilaPersona
                    persona={p}
                    numero={numeroDe(orden, p.id)}
                    total={personas.length}
                    deshabilitada={responder.isPending}
                    alTocar={() => setOrden((o) => tocarPersona(o, p.id))}
                    alMover={(delta) => setOrden((o) => moverPersona(o, p.id, delta))}
                  />
                </li>
              ))}
            </ul>
          </section>
          <AvisoEnvio error={responder.error} />
          <div className="juego-pie">
            <p className="juego-ayuda" role="status">
              {faltan > 0 ? `Te ${faltan === 1 ? "falta 1 persona" : `faltan ${faltan} personas`} por numerar.` : "¡Listo! Revisa tu orden."}
            </p>
            <Boton onClick={revisar} disabled={faltan > 0 || responder.isPending}>
              {responder.isPending ? "Revisando…" : "Revisar"}
            </Boton>
          </div>
        </>
      )}
    </div>
  );
}

type PropsPersona = {
  persona: PersonaFila;
  numero: number | null;
  total: number;
  deshabilitada: boolean;
  alTocar: () => void;
  alMover: (delta: -1 | 1) => void;
};

function FilaPersona({ persona, numero, total, deshabilitada, alTocar, alMover }: PropsPersona) {
  const boton = (
    <button type="button" className="persona" aria-pressed={numero !== null} disabled={deshabilitada} onClick={alTocar}>
      <span className="persona-emoji" aria-hidden="true">
        {persona.emoji}
      </span>
      <span className="persona-texto">
        <span>{persona.descripcion}</span>
        {persona.dice && <span className="persona-dice">«{persona.dice}»</span>}
      </span>
      <span className="persona-numero" aria-hidden="true">
        {numero ?? "?"}
      </span>
      <span className="sr-solo">{numero ? `Turno ${numero}.` : "Sin turno."}</span>
    </button>
  );
  if (numero === null) return boton;
  return (
    <div className="persona-envoltura">
      {boton}
      <div className="persona-flechas">
        <button
          type="button"
          className="persona-flecha"
          aria-label={`Adelantar turno: ${persona.descripcion}`}
          disabled={deshabilitada || numero === 1}
          onClick={() => alMover(-1)}
        >
          ▲
        </button>
        <button
          type="button"
          className="persona-flecha"
          aria-label={`Atrasar turno: ${persona.descripcion}`}
          disabled={deshabilitada || numero === total}
          onClick={() => alMover(1)}
        >
          ▼
        </button>
      </div>
    </div>
  );
}

function Resultado({
  resultado,
  momento,
  alJugarOtraVez,
}: {
  resultado: ResultadoLaFila;
  momento: Momento | null;
  alJugarOtraVez: () => void;
}) {
  const tituloRef = useFocoAlMontar<HTMLHeadingElement>();
  const porId = new Map(resultado.personas.map((p) => [p.id, p]));
  const perfecto = resultado.aciertos === resultado.total;
  return (
    <>
      <Tarjeta tono={perfecto ? "verde" : "naranja"} aria-labelledby="resultado-titulo">
        <h2 id="resultado-titulo" ref={tituloRef} tabIndex={-1} className="juego-foco">
          {perfecto ? "¡Fila perfecta! " : "Casi… "}
          {resultado.aciertos} de {resultado.total}
        </h2>
        <p className="secundario">Orden correcto:</p>
        <ol className="orden-correcto">
          {resultado.orden_correcto.map((id, i) => {
            const p = porId.get(id);
            return (
              <li key={id}>
                {i + 1}. <span aria-hidden="true">{p?.emoji}</span>
                <span className="sr-solo">{p?.descripcion ?? id}</span>
              </li>
            );
          })}
        </ol>
      </Tarjeta>

      <section className="juego-encabezado" aria-labelledby="tu-orden-titulo">
        <h2 id="tu-orden-titulo">Tu orden</h2>
        <ol className="fila-resultado">
          {resultado.personas.map((p) => (
            <Tarjeta key={p.id} como="li" tono={p.acierto ? "neutro" : "rojo"}>
              <div className="fila-resultado-item">
                <span className="fila-posicion">{p.posicion}</span>
                <span className="persona-emoji" aria-hidden="true">
                  {p.emoji}
                </span>
                <div className="persona-texto">
                  <span>{p.descripcion}</span>
                  <div className="juego-pills">
                    <Marca acierto={p.acierto}>{p.acierto ? "Bien ubicada" : "Mal ubicada"}</Marca>
                    {p.prioritaria ? <Pill color="naranja">Atención prioritaria</Pill> : <Pill color="gris">Turno regular</Pill>}
                  </div>
                  <p>{p.motivo}</p>
                  <CitaDelManual fuentes={[p.fuente]} />
                </div>
              </div>
            </Tarjeta>
          ))}
        </ol>
      </section>

      <Tarjeta tono="azul" aria-labelledby="regla-titulo">
        <h2 id="regla-titulo">La regla</h2>
        <p>{resultado.regla}</p>
        <CitaDelManual fuentes={resultado.fuentes} />
      </Tarjeta>

      {resultado.repetido && <AvisoRepetido />}
      <AvanceHabilidades habilidades={resultado.habilidades} />
      <AccionesFinales momento={momento} alJugarOtraVez={alJugarOtraVez} />
    </>
  );
}

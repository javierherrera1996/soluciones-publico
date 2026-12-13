import { useEffect, useRef, useState } from "react";
import { Boton } from "../componentes/Boton";
import { EstadoCargando } from "../componentes/EstadoSeccion";
import { Tarjeta } from "../componentes/Tarjeta";
import { useItemJuego, useResponderJuego } from "../juegos/consultas";
import { acotarAnimo, caraDeAnimo, recorrerConversacion, textoEfecto } from "../juegos/logica";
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
  Marca,
  useParametrosJuego,
  vibrar,
} from "../juegos/piezas";
import type { JuegoTermometro, Momento, RespuestaTermometro, ResultadoTermometro } from "../juegos/tipos";
import { comprobarResultadoTermometro, comprobarTermometro } from "../juegos/validar";
import { useFocoAlMontar } from "../practica/piezas";
import "../juegos/juegos.css";

const NOMBRE = "Termómetro";

/** /jugar/termometro: cada respuesta mueve el ánimo del ciudadano; hay que llegar a la meta. */
export function JugarTermometro() {
  const { habilidad, momento } = useParametrosJuego();
  const [ronda, setRonda] = useState(0);
  const consulta = useItemJuego("termometro", habilidad, ronda, comprobarTermometro);

  if (!consulta.data) {
    return (
      <div className="juego-pantalla">
        <EncabezadoJuego tipo="Decidir" juego={NOMBRE} titulo={NOMBRE} momento={momento} />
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

type PropsTermometro = { animo: number; meta: number; efecto: { valor: number; clave: number } | null };

/** Termómetro 0–100 con la marca de la meta, la cara del ciudadano y el cambio flotante («+25», «−20»). */
export function Termometro({ animo, meta, efecto }: PropsTermometro) {
  const a = acotarAnimo(animo);
  const cara = caraDeAnimo(a);
  const nivel = a < 40 ? "termometro-nivel-bajo" : a >= meta ? "termometro-nivel-alto" : "";
  return (
    <Tarjeta className="termometro-fijo" aria-label="Ánimo del ciudadano">
      <div className="termometro">
        <span className="termometro-cara" aria-hidden="true">
          {cara.emoji}
        </span>
        <div className="termometro-datos">
          <div className="termometro-fila">
            <strong>
              {cara.texto}
              {efecto && (
                <span
                  key={efecto.clave}
                  className={`termometro-efecto ${
                    efecto.valor > 0 ? "termometro-efecto-sube" : efecto.valor < 0 ? "termometro-efecto-baja" : "termometro-efecto-igual"
                  }`}
                  aria-hidden="true"
                >
                  {textoEfecto(efecto.valor)}
                </span>
              )}
            </strong>
            <span>
              <span className="termometro-numero">{a}</span>
              <span className="secundario"> / 100</span>
            </span>
          </div>
          <div
            className="termometro-tubo"
            role="meter"
            aria-label="Ánimo"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={a}
            aria-valuetext={`${a} de 100: ${cara.texto}. Meta: ${meta}.`}
          >
            <span className={`termometro-nivel ${nivel}`} style={{ width: `${a}%` }} />
            <span className="termometro-meta" style={{ left: `${meta}%` }} aria-hidden="true" />
          </div>
          <p className="termometro-meta-texto">
            <span aria-hidden="true">▍</span> Meta: {meta}
          </p>
        </div>
      </div>
    </Tarjeta>
  );
}

type PropsPartida = { juego: JuegoTermometro; momento: Momento | null; alJugarOtraVez: () => void };

function Partida({ juego, momento, alJugarOtraVez }: PropsPartida) {
  const [elegidas, setElegidas] = useState<string[]>([]);
  const responder = useResponderJuego<RespuestaTermometro, ResultadoTermometro>("termometro", comprobarResultadoTermometro);
  const conversacion = recorrerConversacion(juego, elegidas);
  const { actual, animo, pasos, terminada } = conversacion;
  const ultimo = pasos.at(-1);
  const enviado = useRef(false);

  const enviar = () => {
    enviado.current = true;
    responder.mutate({ itemId: juego.id, cuerpo: { elegidas, momento } });
  };

  // Al llegar a un nodo final se manda el recorrido una sola vez (si falla, «Reintentar»).
  useEffect(() => {
    if (terminada && !enviado.current) enviar();
    // enviar cambia en cada render; basta con reaccionar al final de la conversación.
  }, [terminada]);

  const elegir = (opcionId: string) => {
    const opcion = actual.opciones.find((o) => o.id === opcionId);
    if (!opcion) return;
    const mejor = Math.max(...actual.opciones.map((o) => o.efecto));
    vibrar(opcion.efecto === mejor && opcion.efecto > 0);
    setElegidas((e) => [...e, opcionId]);
  };

  const resultado = responder.data;
  const animoMostrado = resultado ? resultado.animo_final : animo;
  const efecto = ultimo && !resultado ? { valor: ultimo.efecto, clave: pasos.length } : null;

  // Cara del ciudadano en cada burbuja: el ánimo que tenía cuando habló.
  const animoAntes = (i: number) => (i === 0 ? acotarAnimo(juego.animo_inicial) : pasos[i - 1]!.animo);

  return (
    <div className="juego-pantalla">
      <EncabezadoJuego tipo="Decidir" juego={NOMBRE} titulo={juego.titulo} momento={momento} ficticio={juego.ficticio}>
        <CanalCaso canal={juego.canal} />
        {!resultado && <p className="secundario">Llega con el ánimo a {juego.meta} o más. Cada respuesta lo sube o lo baja.</p>}
      </EncabezadoJuego>

      <Termometro animo={animoMostrado} meta={juego.meta} efecto={efecto} />

      {resultado ? (
        <Resultado resultado={resultado} momento={momento} alJugarOtraVez={alJugarOtraVez} />
      ) : (
        <>
          <section className="chat" aria-label="Conversación">
            {pasos.map((p, i) => (
              <div key={`${i}-${p.nodo.id}`} className="chat">
                <Burbuja de="ciudadano" cara={caraDeAnimo(animoAntes(i)).emoji}>
                  {p.nodo.ciudadano}
                </Burbuja>
                <Burbuja de="yo">{p.texto}</Burbuja>
              </div>
            ))}
            <div key={actual.id} className="charla-aparece">
              <Burbuja de="ciudadano" cara={caraDeAnimo(animo).emoji}>
                {actual.ciudadano}
              </Burbuja>
            </div>
          </section>

          <p className="sr-solo" role="status">
            {ultimo
              ? `El ánimo ${ultimo.efecto > 0 ? "subió" : ultimo.efecto < 0 ? "bajó" : "no cambió"}: ahora está en ${animo}, ${caraDeAnimo(animo).texto.toLocaleLowerCase("es-CO")}.`
              : ""}
          </p>

          {terminada ? (
            <>
              {responder.isPending && <EstadoCargando texto="Calculando tu resultado…" />}
              <AvisoEnvio error={responder.error} />
              {responder.isError && (
                <div className="juego-pie">
                  <Boton onClick={enviar}>Reintentar</Boton>
                </div>
              )}
            </>
          ) : (
            <Opciones key={actual.id} opciones={actual.opciones} enfocar={pasos.length > 0} alElegir={elegir} />
          )}
        </>
      )}
    </div>
  );
}

function Opciones({
  opciones,
  enfocar,
  alElegir,
}: {
  opciones: JuegoTermometro["nodos"][number]["opciones"];
  enfocar: boolean;
  alElegir: (id: string) => void;
}) {
  const tituloRef = useFocoAlMontar<HTMLHeadingElement>(enfocar);
  return (
    <section className="juego-encabezado" aria-labelledby="opciones-titulo">
      <h2 id="opciones-titulo" ref={tituloRef} tabIndex={-1} className="juego-foco">
        ¿Qué le respondes?
      </h2>
      <div className="juego-opciones">
        {opciones.map((o) => (
          <button key={o.id} type="button" className="respuesta-boton" onClick={() => alElegir(o.id)}>
            {o.texto}
          </button>
        ))}
      </div>
    </section>
  );
}

function Resultado({
  resultado,
  momento,
  alJugarOtraVez,
}: {
  resultado: ResultadoTermometro;
  momento: Momento | null;
  alJugarOtraVez: () => void;
}) {
  const tituloRef = useFocoAlMontar<HTMLHeadingElement>();
  useEffect(() => vibrar(resultado.gano), [resultado.gano]);
  return (
    <>
      <Tarjeta tono={resultado.gano ? "verde" : "naranja"} aria-labelledby="resultado-titulo">
        <h2 id="resultado-titulo" ref={tituloRef} tabIndex={-1} className="juego-foco">
          {resultado.gano ? "🎉 ¡Llegaste a la meta!" : "Casi: no llegó a la meta"}
        </h2>
        <p>
          Ánimo final: <strong>{resultado.animo_final}</strong> de 100 · Meta: {resultado.meta}
        </p>
        <p>
          Acertaste {resultado.aciertos} de {resultado.total} decisiones.
        </p>
        <Burbuja de="ciudadano" cara={caraDeAnimo(resultado.animo_final).emoji}>
          {resultado.final}
        </Burbuja>
      </Tarjeta>

      <section className="juego-encabezado" aria-labelledby="decisiones-titulo">
        <h2 id="decisiones-titulo">Tus decisiones</h2>
        <ol className="decisiones">
          {resultado.recorrido.map((paso, i) => (
            <Tarjeta key={`${i}-${paso.nodo}`} como="li" className="decision">
              <div className="decision-cabeza">
                <strong>Decisión {i + 1}</strong>
                <Marca acierto={paso.acierto}>{paso.acierto ? "La mejor" : "Había una mejor"}</Marca>
              </div>
              <p className="secundario">Ciudadano: «{paso.ciudadano}»</p>
              <p>
                Tú: «{paso.elegida.texto}» <span className="secundario">({textoEfecto(paso.elegida.efecto)})</span>
              </p>
              <p>{paso.retro}</p>
              {paso.mejor && (
                <div className="decision-mejor">
                  <p>
                    <strong>Mejor:</strong> «{paso.mejor.texto}»
                  </p>
                  <p className="secundario">{paso.mejor.retro}</p>
                </div>
              )}
              <CitaDelManual fuentes={[paso.fuente]} />
            </Tarjeta>
          ))}
        </ol>
      </section>

      {resultado.repetido && <AvisoRepetido />}
      <AvanceHabilidades habilidades={resultado.habilidades} />
      <AccionesFinales momento={momento} alJugarOtraVez={alJugarOtraVez} />
    </>
  );
}

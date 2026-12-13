// Las cuatro formas de mostrar una Pregunta del Manual (HAC-46): verdadero o falso que se desliza, escena con imagen,
// chat con el ciudadano y caso corto con un personaje. La franja de abajo da la retroalimentación con el Manual.
import { useEffect, useRef, useState, type PointerEvent as EventoPuntero } from "react";
import { Boton } from "../componentes/Boton";
import { Pill } from "../componentes/Pill";
import { clases } from "../componentes/clases";
import { nombreHabilidad } from "../juegos/logica";
import { Burbuja, CitaDelManual } from "../juegos/piezas";
import type { Fuente, Imagen, Pregunta } from "../juegos/tipos";
import { useFocoAlMontar } from "../practica/piezas";
import { grupoDe } from "../preguntas/formato";
import { DIMENSION } from "../sesion/hoy/textos";
import { estiloPregunta, indiceVerdaderoFalso } from "./leccion";
import "./pregunta.css";

/** Lo que pasó al responder (con la API o, en un repaso, en el front). */
export type Respondida = {
  elegida: number;
  correcta: boolean;
  indiceCorrecto: number;
  explicacion: string;
  fuentes: Fuente[];
  /** «¡3 seguidas!» si toca. */
  racha: string | null;
};

type PropsVista = {
  pregunta: Pregunta;
  respondida: Respondida | null;
  enviando: boolean;
  /** Repaso de una pregunta fallada antes. */
  repaso: boolean;
  enfocar: boolean;
  alResponder: (indice: number) => void;
};

/** Elige la vista según estiloPregunta. */
export function VistaPregunta(props: PropsVista) {
  const estilo = estiloPregunta(props.pregunta);
  const habilidad = props.pregunta.habilidad;
  const grupo = habilidad ? grupoDe(habilidad) : null;
  const dimension = grupo ? DIMENSION[grupo] : null;
  return (
    <section className="pregunta" aria-labelledby="pregunta-enunciado">
      <div className="juego-pills">
        {props.repaso && <Pill color="naranja">Repaso: la fallaste antes</Pill>}
        {dimension && <Pill color={dimension.color}>{dimension.nombre}</Pill>}
        {habilidad && <Pill color={dimension?.color ?? "azul"}>{nombreHabilidad(habilidad)}</Pill>}
      </div>
      {props.pregunta.imagen && <Escena imagen={props.pregunta.imagen} />}
      {estilo === "verdadero_falso" && <VerdaderoFalso {...props} />}
      {estilo === "imagen" && <OpcionMultiple {...props} />}
      {estilo === "chat" && <Chat {...props} />}
      {estilo === "caso" && <CasoCorto {...props} />}
    </section>
  );
}

function Enunciado({ texto, enfocar, className }: { texto: string; enfocar: boolean; className?: string }) {
  const ref = useFocoAlMontar<HTMLHeadingElement>(enfocar);
  return (
    <h2 id="pregunta-enunciado" ref={ref} tabIndex={-1} className={clases("juego-foco", className)}>
      {texto}
    </h2>
  );
}

// Escena con imagen -----------------------------------------------------------------------------

/** La escena arriba, con «Ampliar» que la abre grande en un diálogo (Escape o «Cerrar» lo cierran). */
export function Escena({ imagen }: { imagen: Imagen }) {
  const [abierta, setAbierta] = useState(false);
  const botonRef = useRef<HTMLButtonElement>(null);
  const cerrarRef = useRef<HTMLButtonElement>(null);
  const cerrar = () => {
    setAbierta(false);
    botonRef.current?.focus();
  };

  useEffect(() => {
    if (!abierta) return;
    cerrarRef.current?.focus();
    const alTeclado = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        setAbierta(false);
        botonRef.current?.focus();
      } else if (e.key === "Tab") {
        // El único control del diálogo es «Cerrar»: el foco no sale de ahí.
        e.preventDefault();
        cerrarRef.current?.focus();
      }
    };
    document.addEventListener("keydown", alTeclado);
    return () => document.removeEventListener("keydown", alTeclado);
  }, [abierta]);

  return (
    <figure className="escena">
      <div className="escena-marco">
        <img src={imagen.url} alt={imagen.alt} onClick={() => setAbierta(true)} />
        <button
          ref={botonRef}
          type="button"
          className="escena-ampliar"
          aria-label="Ampliar la imagen"
          onClick={() => setAbierta(true)}
        >
          <span aria-hidden="true">🔍 Ampliar</span>
        </button>
      </div>
      {imagen.credito && <figcaption>{imagen.credito}</figcaption>}
      {abierta && (
        <div className="escena-fondo" onClick={cerrar}>
          <div
            className="escena-dialogo"
            role="dialog"
            aria-modal="true"
            aria-label="Imagen ampliada"
            onClick={(e) => e.stopPropagation()}
          >
            <img src={imagen.url} alt={imagen.alt} />
            <p className="escena-alt">{imagen.alt}</p>
            <button ref={cerrarRef} type="button" className="boton boton-secundario" onClick={cerrar}>
              Cerrar
            </button>
          </div>
        </div>
      )}
    </figure>
  );
}

// Botones de opción ------------------------------------------------------------------------------

type PropsOpcion = {
  texto: string;
  indice: number;
  respondida: Respondida | null;
  enviando: boolean;
  alResponder: (indice: number) => void;
  className?: string;
};

/** Botón de una opción. Al responder: ✓ en la correcta y ✗ en la elegida si falló (con texto, no solo color). */
function BotonOpcion({ texto, indice, respondida, enviando, alResponder, className }: PropsOpcion) {
  const esCorrecta = respondida !== null && indice === respondida.indiceCorrecto;
  const elegidaMal = respondida !== null && indice === respondida.elegida && !respondida.correcta;
  return (
    <button
      type="button"
      className={clases(
        "respuesta-boton",
        className,
        esCorrecta && "opcion-correcta",
        elegidaMal && "opcion-mal",
        respondida !== null && !esCorrecta && !elegidaMal && "opcion-apagada",
      )}
      disabled={respondida !== null || enviando}
      onClick={() => alResponder(indice)}
    >
      <span>{texto}</span>
      {esCorrecta && (
        <span className="opcion-etiqueta">
          <span aria-hidden="true">✓</span> Correcta
        </span>
      )}
      {elegidaMal && (
        <span className="opcion-etiqueta">
          <span aria-hidden="true">✗</span> Tu respuesta
        </span>
      )}
    </button>
  );
}

function ListaOpciones({ pregunta, respondida, enviando, alResponder }: PropsVista) {
  return (
    <div className="juego-opciones">
      {pregunta.opciones.map((texto, i) => (
        <BotonOpcion key={i} texto={texto} indice={i} respondida={respondida} enviando={enviando} alResponder={alResponder} />
      ))}
    </div>
  );
}

// Opción múltiple con escena ---------------------------------------------------------------------

function OpcionMultiple(props: PropsVista) {
  return (
    <>
      <Enunciado texto={props.pregunta.enunciado} enfocar={props.enfocar} />
      <ListaOpciones {...props} />
    </>
  );
}

// Caso corto ---------------------------------------------------------------------------------------

/** Un personaje que piensa (🤔) con el enunciado en un globo; 😊 si aciertas, 😟 si no. */
function CasoCorto(props: PropsVista) {
  const { respondida } = props;
  const cara = respondida ? (respondida.correcta ? "😊" : "😟") : "🤔";
  return (
    <>
      <div className="caso-corto">
        <span className="caso-personaje" aria-hidden="true">
          {cara}
        </span>
        <div className="caso-globo">
          <Enunciado texto={props.pregunta.enunciado} enfocar={props.enfocar} className="caso-enunciado" />
        </div>
      </div>
      <ListaOpciones {...props} />
    </>
  );
}

// Chat -----------------------------------------------------------------------------------------------

/** Las opciones son frases: elige cuál le dices al ciudadano. Reacciona con 🙂 si aciertas o 😠 si no. */
function Chat(props: PropsVista) {
  const { pregunta, respondida, enviando, alResponder } = props;
  const cara = respondida ? (respondida.correcta ? "🙂" : "😠") : "😐";
  const enviada = respondida ? pregunta.opciones[respondida.elegida] : null;
  return (
    <>
      <div className="chat-contexto">
        <Enunciado texto={pregunta.enunciado} enfocar={props.enfocar} className="chat-enunciado" />
      </div>
      <div className="chat" aria-live="polite">
        <Burbuja de="ciudadano" cara="🧑" etiqueta="El ciudadano espera tu respuesta.">
          <span className="charla-emoji" aria-hidden="true">
            …
          </span>
        </Burbuja>
        {enviada && (
          <>
            <div className="charla-aparece">
              <Burbuja de="yo">{enviada}</Burbuja>
            </div>
            <div className="charla-aparece">
              <Burbuja de="ciudadano" cara={cara} etiqueta="El ciudadano:">
                <em>{respondida?.correcta ? "(Sonríe y se tranquiliza)" : "(Frunce el ceño)"}</em>
              </Burbuja>
            </div>
          </>
        )}
      </div>
      <p className="secundario">{respondida ? "Las opciones:" : "Toca lo que le dirías:"}</p>
      <div className="juego-opciones">
        {pregunta.opciones.map((texto, i) => (
          <BotonOpcion
            key={i}
            texto={texto}
            indice={i}
            respondida={respondida}
            enviando={enviando}
            alResponder={alResponder}
            className="respuesta-chat"
          />
        ))}
      </div>
    </>
  );
}

// Verdadero o falso -------------------------------------------------------------------------------------

/** Píxeles que hay que arrastrar la tarjeta para responder. */
export const UMBRAL_DESLIZAR = 90;

/** Tarjeta que se desliza: a la derecha es Verdadero, a la izquierda Falso. También hay dos botones grandes. */
function VerdaderoFalso({ pregunta, respondida, enviando, enfocar, alResponder }: PropsVista) {
  const [dx, setDx] = useState(0);
  const [arrastrando, setArrastrando] = useState(false);
  const inicio = useRef<number | null>(null);
  const bloqueada = respondida !== null || enviando;
  const iVerdadero = indiceVerdaderoFalso(pregunta.opciones, true);
  const iFalso = indiceVerdaderoFalso(pregunta.opciones, false);

  const empezar = (e: EventoPuntero<HTMLDivElement>) => {
    if (bloqueada) return;
    inicio.current = e.clientX;
    setArrastrando(true);
    e.currentTarget.setPointerCapture?.(e.pointerId);
  };
  const mover = (e: EventoPuntero<HTMLDivElement>) => {
    if (inicio.current === null) return;
    const recorrido = e.clientX - inicio.current;
    setDx(Math.max(-12, Math.min(12, recorrido / 4)));
  };
  const soltar = (e: EventoPuntero<HTMLDivElement>) => {
    if (inicio.current === null) return;
    const recorrido = e.clientX - inicio.current;
    inicio.current = null;
    setArrastrando(false);
    setDx(0);
    if (Math.abs(recorrido) >= UMBRAL_DESLIZAR) alResponder(recorrido > 0 ? iVerdadero : iFalso);
  };
  const cancelar = () => {
    inicio.current = null;
    setArrastrando(false);
    setDx(0);
  };

  const pista = dx > 5 ? "verdadero" : dx < -5 ? "falso" : null;
  const elegida = respondida ? (respondida.elegida === iVerdadero ? "verdadero" : "falso") : null;
  const sello = elegida ?? pista;

  return (
    <>
      <div
        className={clases(
          "vf-tarjeta",
          arrastrando && "vf-arrastrando",
          respondida && (respondida.correcta ? "vf-bien" : "vf-mal"),
        )}
        style={{ transform: `translateX(${dx}px) rotate(${dx / 14}deg)` }}
        onPointerDown={empezar}
        onPointerMove={mover}
        onPointerUp={soltar}
        onPointerCancel={cancelar}
        data-testid="tarjeta-vf"
      >
        {sello && (
          <span className={`vf-sello vf-sello-${sello}`} aria-hidden="true">
            {sello === "verdadero" ? "VERDADERO" : "FALSO"}
          </span>
        )}
        <p className="vf-etiqueta">¿Verdadero o falso?</p>
        <Enunciado texto={pregunta.enunciado} enfocar={enfocar} className="vf-enunciado" />
        {!respondida && (
          <p className="vf-ayuda" aria-hidden="true">
            ← Falso · desliza · Verdadero →
          </p>
        )}
      </div>
      <div className="vf-botones">
        <BotonOpcion
          texto="Falso"
          indice={iFalso}
          respondida={respondida}
          enviando={enviando}
          alResponder={alResponder}
          className="vf-boton vf-boton-falso"
        />
        <BotonOpcion
          texto="Verdadero"
          indice={iVerdadero}
          respondida={respondida}
          enviando={enviando}
          alResponder={alResponder}
          className="vf-boton vf-boton-verdadero"
        />
      </div>
    </>
  );
}

// Franja de retroalimentación ----------------------------------------------------------------------------

type PropsFranja = { pregunta: Pregunta; respondida: Respondida; alContinuar: () => void; ultima: boolean };

const EJEMPLOS_EN_ATENCION: Readonly<Record<string, string>> = {
  protocolos_atencion: "Buenos días. Soy Laura. Cuénteme qué necesita y revisamos el siguiente paso.",
  atencion_diferencial: "¿Prefiere que le explique el trámite en voz alta o que le deje los pasos por escrito?",
  gestion_peticiones: "Conserve este número de radicado. Le sirve para consultar el estado de su solicitud.",
  lenguaje_claro: "Para que podamos revisar su solicitud, adjunte una copia del documento por ambos lados.",
  empatia: "Entiendo que volver hasta acá le tomó tiempo. Revisemos qué podemos resolver hoy.",
  manejo_conflicto: "Veo que esto le preocupa. Si le parece, primero revisamos qué pasó y luego vemos sus opciones.",
  autocuidado: "Voy a pedirle a mi compañera que cubra el puesto un momento para poder retomar la atención con calma.",
  orientacion_ciudadania: "En el primer piso está el punto de orientación. Allí le indican a qué ventanilla pasar.",
  trabajo_equipo: "Le explico a mi compañero qué revisamos para que usted pueda seguir sin contar todo de nuevo.",
  adaptacion_aprendizaje: "Cambió el formulario. Antes de que lo llene, revisemos juntos qué datos pide ahora.",
};

/** Retroalimentación con la explicación, la fuente y un ejemplo de aplicación. */
export function FranjaResultado({ pregunta, respondida, alContinuar, ultima }: PropsFranja) {
  const tituloRef = useFocoAlMontar<HTMLParagraphElement>();
  const correcta = pregunta.opciones[respondida.indiceCorrecto];
  const elegida = pregunta.opciones[respondida.elegida];
  const ejemplo = pregunta.habilidad ? EJEMPLOS_EN_ATENCION[pregunta.habilidad] : undefined;
  return (
    <>
      <section
        className={clases("franja", respondida.correcta ? "franja-bien" : "franja-mal")}
        aria-labelledby="franja-titulo"
      >
        <p id="franja-titulo" ref={tituloRef} tabIndex={-1} className="franja-titulo juego-foco">
          <span aria-hidden="true">{respondida.correcta ? "✓ " : "✗ "}</span>
          {respondida.correcta ? "¡Correcto!" : "Casi…"}
        </p>
        {respondida.racha && (
          <p className="franja-racha" role="status">
            <span aria-hidden="true">🔥 </span>
            {respondida.racha}
          </p>
        )}
        {!respondida.correcta && correcta && (
          <dl className="franja-comparacion">
            {elegida && (
              <div>
                <dt>Lo que marcaste</dt>
                <dd>{elegida}</dd>
              </div>
            )}
            <div>
              <dt>Respuesta correcta</dt>
              <dd>{correcta}</dd>
            </div>
          </dl>
        )}
        {respondida.explicacion && <p>{respondida.explicacion}</p>}
        {ejemplo && (
          <details className="franja-ejemplo">
            <summary>Ver un ejemplo en atención</summary>
            <blockquote>{ejemplo}</blockquote>
          </details>
        )}
        <CitaDelManual fuentes={respondida.fuentes} />
      </section>
      <div className="juego-pie">
        <Boton onClick={alContinuar}>{ultima ? "Terminar" : "Continuar"}</Boton>
      </div>
    </>
  );
}

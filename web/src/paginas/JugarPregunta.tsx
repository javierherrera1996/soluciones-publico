import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router";
import { EstadoCargando, EstadoError } from "../componentes/EstadoSeccion";
import { Tarjeta } from "../componentes/Tarjeta";
import { esNoEncontrado, useCerrarLeccion, usePreguntaSiguiente, useResponderPregunta } from "../juegos/consultas";
import { rutaSesionHecha } from "../juegos/logica";
import {
  AccionesFinales,
  AvanceHabilidades,
  AvisoEnvio,
  EncabezadoJuego,
  SinCasos,
  useParametrosJuego,
  vibrar,
} from "../juegos/piezas";
import type { Momento, Pregunta } from "../juegos/tipos";
import { MENSAJE_INESPERADO } from "../lib/api";
import { useFocoAlMontar } from "../practica/piezas";
import {
  avanceLeccion,
  calificarRepaso,
  crearLeccion,
  marcarSinMas,
  mensajeRacha,
  registrarNueva,
  registrarRepaso,
  siguientePaso,
  tamanoLeccion,
  type EstadoLeccion,
} from "../pregunta/leccion";
import { FranjaResultado, VistaPregunta, type Respondida } from "../pregunta/VistasPregunta";
import "../juegos/juegos.css";
import "../pregunta/pregunta.css";

const NOMBRE = "Pregunta del Manual";
const SIN_PREGUNTAS = "Por hoy ya respondiste todas las preguntas disponibles. Vuelve mañana.";

/** /jugar/pregunta (HAC-46): lección de 3 preguntas (calentamiento) o 5, con las falladas al final. */
export function JugarPregunta() {
  const { habilidad, momento } = useParametrosJuego();
  const [leccion, setLeccion] = useState(0);
  return (
    <Leccion
      key={leccion}
      leccion={leccion}
      habilidad={habilidad}
      momento={momento}
      alJugarOtraVez={() => setLeccion((n) => n + 1)}
    />
  );
}

type PropsLeccion = { leccion: number; habilidad: string | null; momento: Momento | null; alJugarOtraVez: () => void };

/** La pregunta que se ve: la que se acaba de responder (hasta CONTINUAR) o la que toca. */
type EnPantalla = { pregunta: Pregunta; respondida: Respondida; repaso: boolean };

function Leccion({ leccion, habilidad, momento, alJugarOtraVez }: PropsLeccion) {
  const [estado, setEstado] = useState<EstadoLeccion>(() => crearLeccion(tamanoLeccion(momento)));
  const [hechos, setHechos] = useState(0);
  const [enPantalla, setEnPantalla] = useState<EnPantalla | null>(null);
  const [mensajeSinMas, setMensajeSinMas] = useState<string | null>(null);
  const paso = siguientePaso(estado);
  // Se pide la siguiente nueva en cuanto toca (también mientras se lee la franja de la anterior).
  const consulta = usePreguntaSiguiente(habilidad, leccion, paso.tipo === "nueva" ? paso.numero : -1, paso.tipo === "nueva");
  const responder = useResponderPregunta();

  // NO_ENCONTRADO: no hay más preguntas nuevas; la lección sigue con los repasos y termina.
  useEffect(() => {
    if (esNoEncontrado(consulta.error)) {
      setMensajeSinMas(consulta.error.message || SIN_PREGUNTAS);
      setEstado(marcarSinMas);
    }
  }, [consulta.error]);

  const responderNueva = (pregunta: Pregunta, elegida: number) => {
    responder.mutate(
      { preguntaId: pregunta.id, elegida },
      {
        onSuccess: (r) => {
          const nuevo = registrarNueva(estado, pregunta, r);
          setEstado(nuevo);
          vibrar(r.correcta);
          setEnPantalla({
            pregunta,
            repaso: false,
            respondida: {
              elegida,
              correcta: r.correcta,
              indiceCorrecto: r.indice_correcto,
              explicacion: r.explicacion,
              fuentes: r.fuentes,
              racha: r.correcta ? mensajeRacha(nuevo.racha) : null,
            },
          });
        },
      },
    );
  };

  const responderRepaso = (elegida: number) => {
    if (paso.tipo !== "repaso") return;
    const { repaso } = paso;
    const correcta = calificarRepaso(repaso, elegida);
    const nuevo = registrarRepaso(estado, correcta);
    setEstado(nuevo);
    vibrar(correcta);
    setEnPantalla({
      pregunta: repaso.pregunta,
      repaso: true,
      respondida: {
        elegida,
        correcta,
        indiceCorrecto: repaso.resultado.indice_correcto,
        explicacion: repaso.resultado.explicacion,
        fuentes: repaso.resultado.fuentes,
        racha: correcta ? mensajeRacha(nuevo.racha) : null,
      },
    });
  };

  const continuar = () => {
    setEnPantalla(null);
    setHechos((h) => h + 1);
    responder.reset();
  };

  const avance = avanceLeccion(estado, hechos + (enPantalla ? 1 : 0));
  const encabezado = (
    <EncabezadoJuego tipo="Juego rápido" juego={NOMBRE} titulo={NOMBRE} momento={momento}>
      <div className="leccion-avance">
        <div
          className="juego-barra"
          role="progressbar"
          aria-label="Avance de la lección"
          aria-valuemin={0}
          aria-valuemax={avance.total}
          aria-valuenow={avance.hechas}
        >
          <span style={{ width: `${avance.total ? (avance.hechas / avance.total) * 100 : 0}%` }} />
        </div>
        <span className="leccion-cifra">
          {avance.hechas} de {avance.total}
        </span>
      </div>
    </EncabezadoJuego>
  );

  let cuerpo;
  if (enPantalla) {
    cuerpo = (
      <>
        <VistaPregunta
          key={`${hechos}-${enPantalla.repaso ? "repaso-" : ""}${enPantalla.pregunta.id}`}
          pregunta={enPantalla.pregunta}
          respondida={enPantalla.respondida}
          enviando={false}
          repaso={enPantalla.repaso}
          enfocar={false}
          alResponder={() => {}}
        />
        <FranjaResultado
          pregunta={enPantalla.pregunta}
          respondida={enPantalla.respondida}
          alContinuar={continuar}
          ultima={paso.tipo === "fin"}
        />
      </>
    );
  } else if (paso.tipo === "repaso") {
    cuerpo = (
      <VistaPregunta
        key={`${hechos}-repaso-${paso.repaso.pregunta.id}`}
        pregunta={paso.repaso.pregunta}
        respondida={null}
        enviando={false}
        repaso
        enfocar={hechos > 0}
        alResponder={responderRepaso}
      />
    );
  } else if (paso.tipo === "nueva") {
    if (consulta.data) {
      const pregunta = consulta.data;
      cuerpo = (
        <>
          <VistaPregunta
            key={`${hechos}-${pregunta.id}`}
            pregunta={pregunta}
            respondida={null}
            enviando={responder.isPending}
            repaso={false}
            enfocar={hechos > 0}
            alResponder={(i) => responderNueva(pregunta, i)}
          />
          <AvisoEnvio error={responder.error} />
        </>
      );
    } else if (consulta.isError && !esNoEncontrado(consulta.error)) {
      cuerpo = (
        <EstadoError
          titulo="No pudimos traer la pregunta"
          mensaje={consulta.error instanceof Error ? consulta.error.message : MENSAJE_INESPERADO}
          alReintentar={() => void consulta.refetch()}
          reintentando={consulta.isFetching}
        />
      );
    } else {
      cuerpo = <EstadoCargando texto="Buscando una pregunta…" />;
    }
  } else if (estado.respondidas.length === 0) {
    return (
      <div className="juego-pantalla">
        <EncabezadoJuego tipo="Juego rápido" juego={NOMBRE} titulo={NOMBRE} momento={momento} />
        <SinCasos mensaje={mensajeSinMas ?? SIN_PREGUNTAS} momento={momento} />
      </div>
    );
  } else {
    cuerpo = <Cierre estado={estado} momento={momento} alJugarOtraVez={alJugarOtraVez} />;
  }

  return (
    <div className="juego-pantalla">
      {encabezado}
      {cuerpo}
    </div>
  );
}

/** Final de la lección: POST /v1/juegos/pregunta_manual/leccion (si falla, se ignora) y resumen o vuelta a la sesión. */
function Cierre({ estado, momento, alJugarOtraVez }: { estado: EstadoLeccion; momento: Momento | null; alJugarOtraVez: () => void }) {
  const cerrar = useCerrarLeccion();
  const navegar = useNavigate();
  const enviado = useRef(false);
  const tituloRef = useFocoAlMontar<HTMLHeadingElement>();
  const total = new Set(estado.respondidas).size;

  useEffect(() => {
    if (enviado.current) return;
    enviado.current = true;
    cerrar.mutate(
      { preguntas: [...new Set(estado.respondidas)], momento },
      { onSettled: () => momento && navegar(rutaSesionHecha(momento)) },
    );
    // Una sola vez al montarse.
  }, []);

  if (momento) return <EstadoCargando texto="Guardando tu lección…" />;

  const perfecta = estado.aciertosPrimera === total;
  return (
    <>
      <Tarjeta tono={perfecta ? "verde" : "neutro"} className="resumen-juego" aria-labelledby="cierre-titulo">
        <span className="resumen-juego-emoji" aria-hidden="true">
          {perfecta ? "🏆" : "💪"}
        </span>
        <h2 id="cierre-titulo" ref={tituloRef} tabIndex={-1} className="juego-foco">
          {perfecta ? "¡Lección perfecta!" : "¡Lección terminada!"}
        </h2>
        <p className="resumen-juego-cifra">
          {estado.aciertosPrimera} de {total}
        </p>
        <p>a la primera</p>
        {estado.mejorRacha >= 2 && <p className="secundario">Tu mejor racha: {estado.mejorRacha} seguidas</p>}
      </Tarjeta>
      {cerrar.isPending && <EstadoCargando texto="Guardando tu avance…" />}
      {cerrar.data && <AvanceHabilidades habilidades={cerrar.data.habilidades} />}
      <AccionesFinales momento={null} alJugarOtraVez={alJugarOtraVez} />
    </>
  );
}

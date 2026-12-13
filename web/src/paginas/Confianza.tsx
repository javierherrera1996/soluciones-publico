// Juegos de confianza (HAC-28 a HAC-32): consentimiento, los cuatro juegos de la ronda y lo que sigue al guardar.
// El juego abierto va en la URL (?juego=dictador) para que «atrás» vuelva a la lista.
import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { Boton } from "../componentes/Boton";
import { EstadoCargando, EstadoError } from "../componentes/EstadoSeccion";
import { Pill } from "../componentes/Pill";
import { Tarjeta } from "../componentes/Tarjeta";
import { clases } from "../componentes/clases";
import { Consentimiento } from "../confianza/Consentimiento";
import { useAceptarConsentimiento, useEstadoConfianza, useGuardarDecision } from "../confianza/consultas";
import { JuegoBienes, JuegoConfianza, JuegoDictador, JuegoUltimatum } from "../confianza/juegos";
import { INFO_JUEGO, JUEGOS, NOMBRE_RONDA, RONDAS, fechaLarga } from "../confianza/reglas";
import { TarjetaResultado } from "../confianza/TarjetaResultado";
import type { DecisionGuardada, EntradaDecision, EstadoConfianza, JuegoConfianza as Juego, Ronda } from "../confianza/tipos";
import { useSesion } from "../sesion/sesion";
import "../confianza/confianza.css";
import "./paginas.css";

const esJuego = (x: string | null): x is Juego => JUEGOS.includes(x as Juego);
const esRonda = (x: string | null): x is Ronda => RONDAS.includes(x as Ronda);

function hecho(estado: EstadoConfianza, ronda: Ronda, juego: Juego): boolean {
  const deRonda = estado.rondas.find((r) => r.ronda === ronda)?.juegos.find((j) => j.juego === juego);
  return deRonda ? deRonda.hecho : ronda === estado.ronda_disponible && estado.hechos.includes(juego);
}

/** Una ronda donde se puede abrir un juego: la abierta, o la que se acaba de completar (para ver lo guardado). */
function rondaJugable(estado: EstadoConfianza, ronda: Ronda): boolean {
  const info = estado.rondas.find((r) => r.ronda === ronda);
  return info ? info.estado === "abierta" || info.estado === "completa" : ronda === estado.ronda_disponible;
}

/** El juego que sigue: en la demo, el siguiente en orden; para los demás, el próximo que falte. */
function siguienteDe(estado: EstadoConfianza, ronda: Ronda, juego: Juego, esDemo: boolean): Juego | null {
  const i = JUEGOS.indexOf(juego);
  if (esDemo) return JUEGOS[i + 1] ?? null;
  return [...JUEGOS.slice(i + 1), ...JUEGOS.slice(0, i)].find((j) => !hecho(estado, ronda, j)) ?? null;
}

function useFocoAlMontar<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  useEffect(() => ref.current?.focus(), []);
  return ref;
}

export function Confianza() {
  const { perfil } = useSesion();
  const estado = useEstadoConfianza();
  const aceptar = useAceptarConsentimiento();
  const [params, setParams] = useSearchParams();
  const esDemo = perfil?.es_demo === true;

  if (estado.isPending) {
    return (
      <div className="pagina">
        <h1>Juegos de confianza</h1>
        <EstadoCargando />
      </div>
    );
  }
  if (estado.isError) {
    return (
      <div className="pagina">
        <h1>Juegos de confianza</h1>
        <EstadoError
          titulo="No pudimos abrir los juegos"
          mensaje={estado.error.message}
          alReintentar={() => void estado.refetch()}
          reintentando={estado.isFetching}
        />
      </div>
    );
  }

  const e = estado.data;
  if (!e.consentimiento.aceptado) {
    return (
      <div className="pagina confianza">
        <h1>Juegos de confianza</h1>
        <Consentimiento
          texto={e.consentimiento.texto}
          alAceptar={() => aceptar.mutate(e.consentimiento.texto.version)}
          aceptando={aceptar.isPending}
          error={aceptar.error?.message ?? null}
        />
      </div>
    );
  }

  const pedida = params.get("ronda");
  const juego = params.get("juego");
  // La cuenta demo elige la ronda. Los demás juegan la abierta; con un juego abierto se respeta la de la URL
  // mientras sea jugable, para no perder la pantalla de «guardado» cuando la ronda se completa.
  const ronda: Ronda | null =
    esRonda(pedida) && (esDemo || (esJuego(juego) && rondaJugable(e, pedida))) ? pedida : e.ronda_disponible;
  const abrir = (j: Juego, r: Ronda) => setParams({ juego: j, ronda: r });
  const volver = () => setParams(esDemo && ronda ? { ronda } : {});

  if (esJuego(juego) && ronda && rondaJugable(e, ronda)) {
    return (
      <PantallaJuego
        key={`${ronda}-${juego}`}
        juego={juego}
        ronda={ronda}
        yaHecho={!esDemo && hecho(e, ronda, juego)}
        siguiente={siguienteDe(e, ronda, juego, esDemo)}
        alSiguiente={(j) => abrir(j, ronda)}
        alVolver={volver}
      />
    );
  }

  return <Lista estado={e} ronda={ronda} esDemo={esDemo} alJugar={abrir} alCambiarRonda={(r) => setParams({ ronda: r })} />;
}

// Lista de juegos de la ronda ----------------------------------------------------------------------

function Lista({ estado, ronda, esDemo, alJugar, alCambiarRonda }: {
  estado: EstadoConfianza;
  ronda: Ronda | null;
  esDemo: boolean;
  alJugar: (juego: Juego, ronda: Ronda) => void;
  alCambiarRonda: (ronda: Ronda) => void;
}) {
  const proxima = estado.rondas.find((r) => r.estado === "proxima");
  const hechos = ronda ? JUEGOS.filter((j) => hecho(estado, ronda, j)).length : 0;

  return (
    <div className="pagina confianza">
      <div className="pagina-encabezado">
        <h1>Juegos de confianza</h1>
        <Link to="/confianza/resultados" className="enlace">
          Mis resultados{estado.resultados_listos > 0 ? ` (${estado.resultados_listos})` : ""}
        </Link>
      </div>
      <p className="secundario">
        Cuatro juegos cortos con 10 fichas. Es una medición, no una evaluación: no hay respuestas correctas.
      </p>

      {estado.resultados_listos > 0 && (
        <Tarjeta tono="naranja" className="confianza-aviso">
          <span className="ficha ficha-grande" aria-hidden="true" />
          <div>
            <h2>Tienes {estado.fichas_totales} fichas</h2>
            <p>
              {estado.resultados_listos === 1 ? "Ya está tu resultado." : `Ya están ${estado.resultados_listos} resultados.`}{" "}
              <Link to="/confianza/resultados">Ver qué pasó</Link>
            </p>
          </div>
        </Tarjeta>
      )}

      {esDemo ? (
        <div className="selector-ronda" role="group" aria-label="Ronda">
          <p className="secundario">Cuenta demo: juega cualquier ronda y ve el resultado al instante.</p>
          <div className="selector-ronda-opciones">
            {RONDAS.map((r) => (
              <button
                key={r}
                type="button"
                className={clases("selector-ronda-opcion", r === ronda && "activa")}
                aria-pressed={r === ronda}
                onClick={() => alCambiarRonda(r)}
              >
                {NOMBRE_RONDA[r]}
              </button>
            ))}
          </div>
        </div>
      ) : ronda ? (
        <p className="confianza-ronda">
          <Pill color="azul">{NOMBRE_RONDA[ronda]}</Pill>
          <span className="secundario">
            {hechos} de {JUEGOS.length} juegos hechos
          </span>
        </p>
      ) : (
        <Tarjeta tono="verde" className="confianza-aviso">
          <div>
            <h2>¡Ronda completa!</h2>
            <p>
              Gracias por jugar.
              {proxima?.abre ? ` La próxima ronda (${proxima.nombre}) abre el ${fechaLarga(proxima.abre)}.` : ""}
            </p>
          </div>
        </Tarjeta>
      )}

      {ronda && (
        <ul className="confianza-juegos">
          {JUEGOS.map((j, i) => {
            const listo = hecho(estado, ronda, j);
            return (
              <Tarjeta key={j} como="li" className={clases("tarjeta-juego", `tarjeta-juego-${j}`, listo && "tarjeta-juego-hecha")}>
                <div className="tarjeta-juego-cabeza">
                  <span className="tarjeta-juego-numero" aria-hidden="true">
                    {i + 1}
                  </span>
                  <h2>{INFO_JUEGO[j].nombre}</h2>
                  {listo ? <Pill color="verde">Hecho</Pill> : <Pill>Por jugar</Pill>}
                </div>
                <p>{INFO_JUEGO[j].resumen}</p>
                {(!listo || esDemo) && (
                  <Boton
                    variante={listo ? "secundario" : "principal"}
                    onClick={() => alJugar(j, ronda)}
                    aria-label={`${listo ? "Jugar otra vez" : "Jugar"}: ${INFO_JUEGO[j].nombre}`}
                  >
                    {listo ? "Jugar otra vez" : "Jugar"}
                  </Boton>
                )}
              </Tarjeta>
            );
          })}
        </ul>
      )}

      <p className="secundario">
        Juegas con colegas de otras entidades, sin nombres. Si no hay suficientes, juegas con jugadores sintéticos y te
        lo decimos en el resultado. Cada ficha suma 1 XP de bonus, aparte de la liga.
      </p>
    </div>
  );
}

// Un juego y lo que pasa al guardarlo --------------------------------------------------------------

function PantallaJuego({ juego, ronda, yaHecho, siguiente, alSiguiente, alVolver }: {
  juego: Juego;
  ronda: Ronda;
  /** Ya lo jugó en esta ronda (y no es la demo): no se vuelve a jugar. */
  yaHecho: boolean;
  siguiente: Juego | null;
  alSiguiente: (juego: Juego) => void;
  alVolver: () => void;
}) {
  const guardar = useGuardarDecision();
  const [guardada, setGuardada] = useState<DecisionGuardada | null>(null);
  const titulo = useFocoAlMontar<HTMLHeadingElement>();
  const confirmar = (decision: EntradaDecision["decision"]) =>
    guardar.mutate({ ronda, juego, decision } as EntradaDecision, { onSuccess: setGuardada });
  const props = { guardando: guardar.isPending };

  return (
    <div className="pagina confianza">
      <header className="juego-encabezado">
        <div className="juego-encabezado-fila">
          <p className="juego-etiqueta">
            {NOMBRE_RONDA[ronda]} · Juego {JUEGOS.indexOf(juego) + 1} de {JUEGOS.length}
          </p>
          <button type="button" className="enlace" onClick={alVolver}>
            Volver a los juegos
          </button>
        </div>
        <h1 ref={titulo} tabIndex={-1}>
          {INFO_JUEGO[juego].nombre}
        </h1>
      </header>

      {guardada ? (
        <Hecho guardada={guardada} siguiente={siguiente} alSiguiente={alSiguiente} alVolver={alVolver} />
      ) : yaHecho ? (
        <Tarjeta tono="verde" className="hecho-espera">
          <h2>Ya jugaste este juego en esta ronda</h2>
          <p>
            Cada juego se decide una vez por ronda. <Link to="/confianza/resultados">Ver mis resultados</Link>
          </p>
        </Tarjeta>
      ) : (
        <>
          {juego === "dictador" && <JuegoDictador {...props} alConfirmar={confirmar} />}
          {juego === "ultimatum" && <JuegoUltimatum {...props} alConfirmar={confirmar} />}
          {juego === "confianza" && <JuegoConfianza {...props} alConfirmar={confirmar} />}
          {juego === "bienes_publicos" && <JuegoBienes {...props} alConfirmar={confirmar} />}
          {guardar.isError && (
            <p className="aviso-error" role="alert">
              {guardar.error.message}
            </p>
          )}
        </>
      )}
    </div>
  );
}

function Hecho({ guardada, siguiente, alSiguiente, alVolver }: {
  guardada: DecisionGuardada;
  siguiente: Juego | null;
  alSiguiente: (juego: Juego) => void;
  alVolver: () => void;
}) {
  const titulo = useFocoAlMontar<HTMLHeadingElement>();
  return (
    <div className="hecho" aria-live="polite">
      {guardada.resultado ? (
        <>
          <h2 ref={titulo} tabIndex={-1}>
            ¡Listo! Esto fue lo que pasó
          </h2>
          <TarjetaResultado resultado={guardada.resultado} />
        </>
      ) : (
        <Tarjeta tono="azul" className="hecho-espera">
          <h2 ref={titulo} tabIndex={-1}>
            ¡Decisión guardada!
          </h2>
          <p>
            Te emparejamos con colegas de otra entidad. Tu resultado estará listo el{" "}
            <strong>{fechaLarga(guardada.resultado_desde)}</strong>.
          </p>
        </Tarjeta>
      )}
      <div className="hecho-acciones">
        {siguiente && (
          <Boton onClick={() => alSiguiente(siguiente)}>Siguiente: {INFO_JUEGO[siguiente].nombre}</Boton>
        )}
        <Link to="/confianza/resultados" className={clases("boton", siguiente ? "boton-secundario" : "boton-principal")}>
          <span>Ver mis resultados</span>
        </Link>
        <Boton variante="secundario" onClick={alVolver}>
          Volver a los juegos
        </Boton>
      </div>
    </div>
  );
}

// /jugar/traducelo (HAC-50): una frase difícil de funcionario, un reloj de 40 s y un campo para reescribirla en
// lenguaje claro. El evaluador califica claridad, brevedad y que no se pierdan datos.
import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { Boton } from "../componentes/Boton";
import { EstadoCargando, EstadoError } from "../componentes/EstadoSeccion";
import { Pill } from "../componentes/Pill";
import { Tarjeta } from "../componentes/Tarjeta";
import { ErrorApi } from "../lib/api";
import { useFocoAlMontar } from "../practica/piezas";
import { useFraseTraducelo, useResponderTraducelo } from "../conversacion/consultas";
import { AccionesFinales, Cita, ListaCriterios, Resumen } from "../conversacion/Resultado";
import { MAX_TEXTO, PROBLEMA, SIN_REINTENTO, explicarError, leerMomento } from "../conversacion/textos";
import type { FraseTraducelo, TraduceloResultado } from "../conversacion/tipos";
import "../practica/practica.css";
import "../conversacion/conversacion.css";

export function Traducelo() {
  const [parametros] = useSearchParams();
  const habilidad = parametros.get("habilidad");
  const momento = leerMomento(parametros.get("momento"));
  const [intento, setIntento] = useState(0);
  const frase = useFraseTraducelo(habilidad, momento, intento);
  const navegar = useNavigate();
  const otra = () => setIntento((i) => i + 1);

  if (frase.isPending) return <EstadoCargando texto="Buscando una frase difícil…" />;
  if (frase.isError) {
    const e = explicarError(frase.error);
    const sinReintento = frase.error instanceof ErrorApi && SIN_REINTENTO.includes(frase.error.codigo);
    return (
      <div className="ia-juego">
        <EstadoError titulo={e.titulo} mensaje={e.mensaje} alReintentar={sinReintento ? undefined : otra} />
        <div className="ia-acciones">
          <Boton variante="secundario" onClick={() => navegar(momento ? "/sesion?vista=resumen" : "/inicio")}>
            {momento ? "Volver a mi sesión" : "Volver al inicio"}
          </Boton>
        </div>
      </div>
    );
  }
  return <Juego key={`${frase.data.id}-${intento}`} frase={frase.data} momento={momento} alOtra={otra} />;
}

/** Segundos que quedan (puede ser negativo) desde `inicio` hasta `ahora`, en milisegundos. */
export function segundosRestantes(tiempoS: number, inicio: number, ahora: number): number {
  return tiempoS - (ahora - inicio) / 1000;
}

function Reloj({ tiempoS, restantes }: { tiempoS: number; restantes: number }) {
  const cifra = Math.max(0, Math.ceil(restantes));
  const poco = restantes > 0 && restantes <= 10;
  const fraccion = Math.max(0, Math.min(1, restantes / tiempoS));
  return (
    <div className={`tc-reloj${poco ? " tc-reloj--poco" : ""}`}>
      <div className="tc-reloj-fila">
        <span className="tc-reloj-cifra" aria-hidden="true">
          {cifra} s
        </span>
        <span className="secundario">
          {restantes <= 0 ? "Se acabó el tiempo" : poco ? "¡Quedan pocos segundos!" : "Tienes tiempo"}
        </span>
      </div>
      <div
        className={`ia-barra ia-barra-${restantes <= 0 ? "gris" : poco ? "rojo" : "azul"}`}
        role="timer"
        aria-label={`Quedan ${cifra} segundos`}
      >
        <span style={{ width: `${fraccion * 100}%` }} />
      </div>
    </div>
  );
}

function Juego({ frase, momento, alOtra }: { frase: FraseTraducelo; momento: FraseTraducelo["momento"]; alOtra: () => void }) {
  const inicio = useRef(Date.now());
  const [ahora, setAhora] = useState(inicio.current);
  const [detenido, setDetenido] = useState<number | null>(null);
  const [texto, setTexto] = useState("");
  const [errorCampo, setErrorCampo] = useState<string | null>(null);
  const [resultado, setResultado] = useState<TraduceloResultado | null>(null);
  const responder = useResponderTraducelo(frase.id);
  const tituloRef = useFocoAlMontar<HTMLHeadingElement>();
  const id = useId();

  const restantes = segundosRestantes(frase.tiempo_s, inicio.current, detenido ?? ahora);
  const corriendo = detenido === null && restantes > 0;

  useEffect(() => {
    if (!corriendo) return;
    const reloj = window.setInterval(() => setAhora(Date.now()), 250);
    return () => window.clearInterval(reloj);
  }, [corriendo]);

  function alEnviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    if (responder.isPending) return;
    const limpio = texto.trim();
    if (!limpio) {
      setErrorCampo("Escribe tu versión antes de enviarla.");
      return;
    }
    setErrorCampo(null);
    const momentoEnvio = Date.now();
    setDetenido(momentoEnvio);
    const segundos = Math.round(((momentoEnvio - inicio.current) / 1000) * 10) / 10;
    responder.mutate(
      { texto: limpio, segundos, momento: frase.momento ?? momento },
      { onSuccess: setResultado, onError: () => setDetenido(null) },
    );
  }

  if (resultado) return <ResultadoTraducelo frase={frase} resultado={resultado} alOtra={alOtra} />;
  const errorEnvio = responder.isError ? explicarError(responder.error) : null;

  return (
    <div className="ia-juego">
      <header className="ia-encabezado">
        <p className="paso-etiqueta">Tradúcelo claro</p>
        <h1 ref={tituloRef} tabIndex={-1} className="practica-foco">
          {frase.titulo}
        </h1>
        <p className="secundario">{frase.contexto}</p>
      </header>

      <Tarjeta className="tc-frase" aria-label="La frase difícil">
        <p className="paso-etiqueta">Lo que dijo el funcionario</p>
        <blockquote>«{frase.frase_funcionario}»</blockquote>
      </Tarjeta>

      <Reloj tiempoS={frase.tiempo_s} restantes={restantes} />
      {restantes <= 0 && detenido === null && (
        <p className="ia-incierto" role="status">
          Se acabó el tiempo. Puedes enviarla igual para ver cómo te fue, pero esta vez no cuenta para tu avance.
        </p>
      )}

      <form className="campo ia-campo" onSubmit={alEnviar} noValidate aria-busy={responder.isPending}>
        <label htmlFor={`${id}-campo`}>Dilo en lenguaje claro</label>
        <textarea
          id={`${id}-campo`}
          value={texto}
          onChange={(e) => {
            setTexto(e.target.value);
            if (errorCampo) setErrorCampo(null);
          }}
          placeholder="Frases cortas, palabras de todos los días y sin perder ningún dato…"
          rows={4}
          maxLength={MAX_TEXTO}
          readOnly={responder.isPending}
          aria-invalid={errorCampo ? true : undefined}
          aria-describedby={`${id}-ayuda`}
        />
        <p id={`${id}-ayuda`} className="secundario">
          Te calificamos claridad, brevedad y que no se pierda ningún dato.
        </p>
        {errorCampo && (
          <p className="aviso" role="alert">
            {errorCampo}
          </p>
        )}
        {errorEnvio && (
          <div className="aviso" role="alert">
            <strong>{errorEnvio.titulo}.</strong> {errorEnvio.mensaje}
          </div>
        )}
        <Boton type="submit" disabled={responder.isPending}>
          {responder.isPending ? "Calificando…" : "Enviar"}
        </Boton>
      </form>
    </div>
  );
}

function ResultadoTraducelo({ frase, resultado, alOtra }: { frase: FraseTraducelo; resultado: TraduceloResultado; alOtra: () => void }) {
  const tituloRef = useFocoAlMontar<HTMLHeadingElement>();
  return (
    <div className="ia-juego ia-resultado">
      <header className="ia-encabezado">
        <p className="paso-etiqueta">Tradúcelo claro</p>
        <h1 ref={tituloRef} tabIndex={-1} className="practica-foco">
          Tu resultado
        </h1>
      </header>
      {resultado.fuera_de_tiempo && (
        <p className="ia-incierto" role="status">
          Llegó después del tiempo: te mostramos la calificación, pero no cuenta para tu avance.
        </p>
      )}
      <Resumen calificacion={resultado} />
      <ListaCriterios calificacion={resultado} />

      <Tarjeta tono="verde" aria-labelledby="tc-version">
        <h2 id="tc-version">Una versión clara</h2>
        <p>{resultado.version_clara}</p>
        <p className="secundario">Datos que no se podían perder:</p>
        <ul className="tc-lista">
          {resultado.datos_obligatorios.map((d) => (
            <li key={d}>{d}</li>
          ))}
        </ul>
      </Tarjeta>

      <Tarjeta aria-labelledby="tc-problemas">
        <h2 id="tc-problemas">Qué tenía de difícil la frase</h2>
        <p className="secundario">«{frase.frase_funcionario}»</p>
        <div className="pills">
          {resultado.problemas.map((p) => (
            <Pill key={p} color="naranja">
              {PROBLEMA[p] ?? p}
            </Pill>
          ))}
        </div>
        {resultado.fuentes.map((f, i) => (
          <Cita key={i} fuente={f} />
        ))}
      </Tarjeta>

      <AccionesFinales momento={resultado.momento} alOtra={alOtra} textoOtra="Otra frase" />
    </div>
  );
}

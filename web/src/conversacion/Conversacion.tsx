// /jugar/conversacion (HAC-47, HAC-48): chat con el ciudadano simulado, ánimo, «escribiendo…», contador de turnos y,
// al terminar, la calificación por criterio con barra, «incierto» explicado y la cita del Manual.
import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { Boton } from "../componentes/Boton";
import { EstadoCargando, EstadoError } from "../componentes/EstadoSeccion";
import { Pill } from "../componentes/Pill";
import { ErrorApi } from "../lib/api";
import { useFocoAlMontar } from "../practica/piezas";
import { useAbrirConversacion, useCalificarConversacion, useEnviarTurno } from "./consultas";
import { AccionesFinales, ListaCriterios, Resumen } from "./Resultado";
import { ANIMO, CANAL, MAX_TEXTO, SIN_REINTENTO, explicarError, leerMomento } from "./textos";
import type { Animo, ConversacionInicio, ConversacionResultado, Turno } from "./tipos";
import "../practica/practica.css";
import "./conversacion.css";

export function Conversacion() {
  const [parametros] = useSearchParams();
  const habilidad = parametros.get("habilidad");
  const momento = leerMomento(parametros.get("momento"));
  const [intento, setIntento] = useState(0);
  const abrir = useAbrirConversacion(habilidad, momento, intento);
  const navegar = useNavigate();
  const otra = () => setIntento((i) => i + 1);

  if (abrir.isPending) return <EstadoCargando texto="Buscando a alguien que necesita tu ayuda…" />;
  if (abrir.isError) {
    const e = explicarError(abrir.error);
    const sinReintento = abrir.error instanceof ErrorApi && SIN_REINTENTO.includes(abrir.error.codigo);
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
  return <Chat key={abrir.data.id} inicio={abrir.data} alOtra={otra} />;
}

function MedidorAnimo({ animo }: { animo: Animo }) {
  const { texto, color } = ANIMO[animo.nivel];
  return (
    <div className="ia-animo">
      <span className="ia-animo-etiqueta">Ánimo del ciudadano: {texto}</span>
      <div
        className={`ia-barra ia-barra-${color}`}
        role="meter"
        aria-label="Ánimo del ciudadano"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={animo.valor}
        aria-valuetext={texto}
      >
        <span style={{ width: `${animo.valor}%` }} />
      </div>
    </div>
  );
}

function Burbuja({ turno, pendiente = false }: { turno: Turno; pendiente?: boolean }) {
  const ciudadano = turno.autor === "ciudadano";
  return (
    <li className={`ia-burbuja ia-burbuja-${turno.autor}${pendiente ? " ia-burbuja-pendiente" : ""}`}>
      <span className="ia-burbuja-autor">{ciudadano ? "Ciudadano" : "Tú"}</span>
      <p>{turno.texto}</p>
    </li>
  );
}

function Chat({ inicio, alOtra }: { inicio: ConversacionInicio; alOtra: () => void }) {
  const [turnos, setTurnos] = useState<Turno[]>(inicio.turnos);
  const [animo, setAnimo] = useState<Animo>(inicio.animo);
  const [restantes, setRestantes] = useState(inicio.turnos_restantes);
  const [fin, setFin] = useState(false);
  const [texto, setTexto] = useState("");
  const [pendiente, setPendiente] = useState<string | null>(null);
  const [errorCampo, setErrorCampo] = useState<string | null>(null);
  const [resultado, setResultado] = useState<ConversacionResultado | null>(null);
  const enviar = useEnviarTurno(inicio.id);
  const calificar = useCalificarConversacion(inicio.id);
  const tituloRef = useFocoAlMontar<HTMLHeadingElement>();
  const finalRef = useRef<HTMLLIElement>(null);
  const campoRef = useRef<HTMLTextAreaElement>(null);
  const id = useId();

  const usados = inicio.max_turnos - restantes;
  const escribio = turnos.some((t) => t.autor === "servidor");
  const cerrada = fin || restantes === 0;

  useEffect(() => {
    finalRef.current?.scrollIntoView?.({ block: "end", behavior: "smooth" });
  }, [turnos.length, pendiente]);

  function alEnviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    if (enviar.isPending || cerrada) return;
    const limpio = texto.trim();
    if (!limpio) {
      setErrorCampo("Escribe tu mensaje antes de enviarlo.");
      campoRef.current?.focus();
      return;
    }
    setErrorCampo(null);
    setPendiente(limpio);
    setTexto("");
    enviar.mutate(limpio, {
      onSuccess: (r) => {
        setTurnos((previos) => [...previos, r.turno_servidor, r.turno_ciudadano]);
        setAnimo(r.animo);
        setRestantes(r.turnos_restantes);
        setFin(r.fin);
        setPendiente(null);
      },
      onError: () => {
        setTexto(limpio); // no se pierde lo escrito
        setPendiente(null);
      },
    });
  }

  function alTerminar() {
    calificar.mutate(undefined, { onSuccess: setResultado });
  }

  if (resultado) return <ResultadoConversacion resultado={resultado} alOtra={alOtra} />;

  const errorEnvio = enviar.isError ? explicarError(enviar.error) : null;
  const errorCalificar = calificar.isError ? explicarError(calificar.error) : null;

  return (
    <div className="ia-juego">
      <header className="ia-encabezado">
        <p className="paso-etiqueta">Conversación con el ciudadano</p>
        <h1 ref={tituloRef} tabIndex={-1} className="practica-foco">
          {inicio.caso.titulo}
        </h1>
        <div className="ia-encabezado-fila">
          <Pill color="azul">Atiendes {CANAL[inicio.caso.canal] ?? inicio.caso.canal}</Pill>
          <span className="ia-turnos" aria-live="polite">
            Turno {Math.min(usados + 1, inicio.max_turnos)} de {inicio.max_turnos}
          </span>
        </div>
        <MedidorAnimo animo={animo} />
      </header>

      <ol className="ia-chat" role="log" aria-label="Conversación" aria-live="polite">
        {turnos.map((t) => (
          <Burbuja key={t.n} turno={t} />
        ))}
        {pendiente && <Burbuja turno={{ n: -1, autor: "servidor", texto: pendiente }} pendiente />}
        {pendiente && (
          <li className="ia-burbuja ia-burbuja-ciudadano ia-escribiendo" aria-label="El ciudadano está escribiendo">
            <span className="ia-burbuja-autor">Ciudadano</span>
            <p>
              escribiendo<span className="ia-puntos" aria-hidden="true">…</span>
            </p>
          </li>
        )}
        <li ref={finalRef} className="ia-chat-fin" aria-hidden="true" />
      </ol>

      {cerrada ? (
        <p className="ia-aviso-fin" role="status">
          {restantes === 0 ? "Usaste los 6 turnos." : "El ciudadano se despidió."} Mira cómo te fue.
        </p>
      ) : (
        <form className="campo ia-campo" onSubmit={alEnviar} noValidate aria-busy={enviar.isPending}>
          <label htmlFor={`${id}-campo`}>Tu mensaje</label>
          <textarea
            id={`${id}-campo`}
            ref={campoRef}
            value={texto}
            onChange={(e) => {
              setTexto(e.target.value);
              if (errorCampo) setErrorCampo(null);
            }}
            placeholder="Escríbele como lo harías en tu puesto…"
            rows={3}
            maxLength={MAX_TEXTO}
            readOnly={enviar.isPending}
            aria-invalid={errorCampo ? true : undefined}
            aria-describedby={`${id}-ayuda`}
          />
          <p id={`${id}-ayuda`} className="secundario">
            No escribas datos personales, ni siquiera inventados. Te quedan {restantes} {restantes === 1 ? "turno" : "turnos"}.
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
          <Boton type="submit" disabled={enviar.isPending}>
            {enviar.isPending ? "Enviando…" : "Enviar"}
          </Boton>
        </form>
      )}

      {errorCalificar && (
        <div className="aviso" role="alert">
          <strong>{errorCalificar.titulo}.</strong> {errorCalificar.mensaje}
        </div>
      )}
      <div className="ia-acciones">
        <Boton
          variante={cerrada ? "principal" : "secundario"}
          onClick={alTerminar}
          disabled={!escribio || calificar.isPending || enviar.isPending}
        >
          {calificar.isPending ? "Calificando…" : "Terminar y ver mi resultado"}
        </Boton>
        {!escribio && <p className="secundario">Escríbele al menos un mensaje para poder terminar.</p>}
      </div>
    </div>
  );
}

function ResultadoConversacion({ resultado, alOtra }: { resultado: ConversacionResultado; alOtra: () => void }) {
  const tituloRef = useFocoAlMontar<HTMLHeadingElement>();
  return (
    <div className="ia-juego ia-resultado">
      <header className="ia-encabezado">
        <p className="paso-etiqueta">Conversación con el ciudadano</p>
        <h1 ref={tituloRef} tabIndex={-1} className="practica-foco">
          Tu resultado
        </h1>
        <MedidorAnimo animo={resultado.animo} />
      </header>
      <Resumen calificacion={resultado} />
      <ListaCriterios calificacion={resultado} />
      <AccionesFinales momento={resultado.momento} alOtra={alOtra} textoOtra="Otra conversación" />
    </div>
  );
}

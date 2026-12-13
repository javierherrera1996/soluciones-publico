import { useEffect, useId, useState } from "react";
import { Link } from "react-router";
import { avisar } from "../avisos/avisos";
import {
  CONSEJOS,
  consejosHechos,
  entornoNavegador,
  estadoConsejos,
  marcarConsejo,
  mostrarConsejos,
  ocultarConsejos,
  type Consejo,
  type EstadoConsejos,
  type IdConsejo,
} from "./consejos";
import "./consejos.css";

type EventoInstalar = Event & { prompt: () => Promise<void>; userChoice?: Promise<{ outcome: string }> };

/** El aviso de instalación del navegador (Chrome/Android), si llegó. */
let instalacionPendiente: EventoInstalar | null = null;
if (typeof window !== "undefined") {
  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    instalacionPendiente = e as EventoInstalar;
  });
}

type Props = { usuario: string; ahora?: Date; entorno?: ReturnType<typeof entornoNavegador> };

/**
 * «Primeros pasos» en Hoy durante la primera semana: 6 consejos cortos con una sola acción cada uno. Va debajo de
 * «Tu siguiente paso», con menos peso: tarjetas pequeñas, sin color de acción principal. En el celular es un
 * carrusel horizontal; en el computador, una cuadrícula. El texto dice si cada consejo está hecho (el color no va solo).
 */
export function PanelConsejos({ usuario, ahora, entorno }: Props) {
  const idTitulo = useId();
  const [estado, setEstado] = useState<EstadoConsejos>(() => estadoConsejos(usuario, ahora));
  const [env] = useState(() => entorno ?? entornoNavegador());

  useEffect(() => setEstado(estadoConsejos(usuario, ahora)), [usuario, ahora]);

  const hechos = consejosHechos(estado, env);
  if (!mostrarConsejos(estado, hechos, ahora)) return null;

  function usar(consejo: Consejo) {
    marcarConsejo(usuario, consejo.id);
    setEstado(estadoConsejos(usuario));
  }

  async function instalar(consejo: Consejo) {
    if (instalacionPendiente) {
      const evento = instalacionPendiente;
      instalacionPendiente = null;
      await evento.prompt();
    } else {
      avisar("Instálala desde el navegador", {
        tono: "info",
        detalle: "Abre el menú (⋮ o Compartir) y elige «Agregar a la pantalla de inicio».",
      });
    }
    usar(consejo);
  }

  function ocultar() {
    ocultarConsejos(usuario);
    setEstado(estadoConsejos(usuario));
  }

  return (
    <section className="consejos" aria-labelledby={idTitulo}>
      <header className="consejos-encabezado">
        <h2 id={idTitulo} className="consejos-titulo">
          Primeros pasos <span className="consejos-cuenta">· {hechos.size} de {CONSEJOS.length}</span>
        </h2>
        <button type="button" className="consejos-ocultar" onClick={ocultar}>
          Ocultar
        </button>
      </header>
      <div
        className="consejos-barra"
        role="progressbar"
        aria-label="Primeros pasos hechos"
        aria-valuemin={0}
        aria-valuemax={CONSEJOS.length}
        aria-valuenow={hechos.size}
      >
        <span style={{ width: `${(hechos.size / CONSEJOS.length) * 100}%` }} />
      </div>
      <ul className="consejos-lista">
        {CONSEJOS.map((c) => (
          <TarjetaConsejo key={c.id} consejo={c} hecho={hechos.has(c.id)} alUsar={() => usar(c)} alInstalar={() => void instalar(c)} />
        ))}
      </ul>
    </section>
  );
}

function TarjetaConsejo({ consejo, hecho, alUsar, alInstalar }: { consejo: Consejo; hecho: boolean; alUsar: () => void; alInstalar: () => void }) {
  return (
    <li className={hecho ? "consejo consejo--hecho" : "consejo"}>
      <span className="consejo-icono" aria-hidden="true">
        {hecho ? "✓" : consejo.icono}
      </span>
      <div className="consejo-texto">
        <h3>{consejo.titulo}</h3>
        <p>{hecho ? "Hecho." : consejo.detalle}</p>
      </div>
      {!hecho &&
        (consejo.ruta ? (
          <Link to={consejo.ruta} className="consejo-accion" onClick={alUsar}>
            {consejo.accion}
            <span className="consejos-lector">: {consejo.titulo.toLocaleLowerCase("es-CO")}</span>
          </Link>
        ) : (
          <button type="button" className="consejo-accion" onClick={alInstalar}>
            {consejo.accion}
            <span className="consejos-lector">: {consejo.titulo.toLocaleLowerCase("es-CO")}</span>
          </button>
        ))}
    </li>
  );
}

export type { IdConsejo };

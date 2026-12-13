import { Link, useNavigate } from "react-router";
import { Boton } from "../componentes/Boton";
import { Pill, type ColorPill } from "../componentes/Pill";
import { Tarjeta, type TonoTarjeta } from "../componentes/Tarjeta";
import { nombreHabilidad } from "../juegos/logica";
import { useFocoAlMontar } from "../practica/piezas";
import "../juegos/juegos.css";

type TarjetaJuego = {
  ruta: string;
  nombre: string;
  icono: string;
  tipo: "Juego rápido" | "Decidir";
  color: ColorPill;
  tono: TonoTarjeta;
  minutos: string;
  descripcion: string;
  entrena: string[];
};

/** Ícono SVG de trazo (SPEC §15.5: nada de emoji en la interfaz). `d` es el trazo en una caja de 24 × 24. */
function Icono({ d }: { d: string }) {
  return (
    <svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={d} />
    </svg>
  );
}

const ICONO_AUDIO = "M4 14v-2a8 8 0 0 1 16 0v2M4 14a2 2 0 0 1 2-2h1v7H6a2 2 0 0 1-2-2zM20 14a2 2 0 0 0-2-2h-1v7h1a2 2 0 0 0 2-2z";
const ICONO_CONFIANZA = "M12 21s-8-4.5-8-11a4.5 4.5 0 0 1 8-2.8A4.5 4.5 0 0 1 20 10c0 6.5-8 11-8 11z";
const ICONO_SEDE = "M3 21h18M5 21V9l7-5 7 5v12M9 21v-6h6v6M9 11h.01M15 11h.01";
const ICONO_PAUSA = "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM10 9v6M14 9v6";

/** Los cuatro juegos de J (SPEC §16). Las rutas son las del contrato entre pantallas. */
export const JUEGOS: readonly TarjetaJuego[] = [
  {
    ruta: "/jugar/pregunta",
    nombre: "Pregunta del Manual",
    icono: "M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2zM4 19V5M8 7h7",
    tipo: "Juego rápido",
    color: "verde",
    tono: "neutro",
    minutos: "2 min",
    descripcion: "Preguntas cortas sobre el Manual de Servicio a la Ciudadanía. Las que falles vuelven al final.",
    entrena: ["protocolos_atencion", "gestion_peticiones", "atencion_diferencial", "empatia"],
  },
  {
    ruta: "/jugar/que-le-falto",
    nombre: "¿Qué le faltó?",
    icono: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-4-4",
    tipo: "Juego rápido",
    color: "verde",
    tono: "neutro",
    minutos: "1 min",
    descripcion: "Lee la respuesta de un colega a un ciudadano y toca lo que le faltó.",
    entrena: ["gestion_peticiones", "lenguaje_claro", "empatia"],
  },
  {
    ruta: "/jugar/termometro",
    nombre: "Termómetro",
    icono: "M14 14.8V5a2 2 0 0 0-4 0v9.8a4 4 0 1 0 4 0zM12 9v7",
    tipo: "Decidir",
    color: "naranja",
    tono: "neutro",
    minutos: "2 min",
    descripcion: "Elige qué decirle a un ciudadano molesto para que su ánimo llegue a la meta.",
    entrena: ["empatia", "manejo_conflicto"],
  },
  {
    ruta: "/jugar/la-fila",
    nombre: "La fila",
    icono: "M12 3a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5zM8 21v-6l-1-4h10l-1 4v6M5 21h14",
    tipo: "Juego rápido",
    color: "verde",
    tono: "neutro",
    minutos: "1 min",
    descripcion: "Llegaron varias personas al punto de atención. ¿En qué orden las atiendes?",
    entrena: ["atencion_diferencial", "protocolos_atencion"],
  },
];

/** /jugar («Practicar» en el menú): los juegos con su tipo y lo que entrenan, y abajo los juegos de confianza y la pausa. */
export function JugarInicio() {
  const tituloRef = useFocoAlMontar<HTMLHeadingElement>();
  const navegar = useNavigate();
  return (
    <div className="juego-pantalla jugar-catalogo">
      <header className="juego-encabezado">
        <h1 ref={tituloRef} tabIndex={-1} className="juego-foco">
          Practicar
        </h1>
        <p className="secundario">Juegos cortos para practicar lo que pide el Manual. Elige uno y dale.</p>
      </header>
      <Tarjeta tono="morado" className="jugar-tarjeta">
        <div className="jugar-tarjeta-cabeza">
          <span className="jugar-icono" aria-hidden="true"><Icono d={ICONO_SEDE} /></span>
          <div>
            <h2>La sede</h2>
            <p>Retos en la ventanilla, en pixel art: una ciudadana brava, una petición, el sistema caído y una emergencia. Tú decides qué hace Laura.</p>
          </div>
        </div>
        <Link to="/jugar/la-sede" className="boton boton-principal escucha-entrada">Jugar en la sede</Link>
      </Tarjeta>
      <Tarjeta tono="morado" className="jugar-tarjeta">
        <div className="jugar-tarjeta-cabeza">
          <span className="jugar-icono" aria-hidden="true"><Icono d={ICONO_AUDIO} /></span>
          <div>
            <h2>Escucha y decide</h2>
            <p>Tres escenas con audio. Escucha la reacción de la persona y decide cómo seguir.</p>
          </div>
        </div>
        <Link to="/jugar/escucha" className="boton boton-principal escucha-entrada">Practicar con audio</Link>
      </Tarjeta>
      <ul className="jugar-lista">
        {JUEGOS.map((j) => {
          const idTitulo = `jugar-${j.ruta.replace(/\W+/g, "-")}`;
          return (
            <Tarjeta key={j.ruta} como="li" tono={j.tono} className="jugar-tarjeta" aria-labelledby={idTitulo}>
              <div className="jugar-tarjeta-cabeza">
                <span className="jugar-icono" aria-hidden="true">
                  <Icono d={j.icono} />
                </span>
                <div>
                  <h2 id={idTitulo}>{j.nombre}</h2>
                  <div className="juego-pills">
                    <Pill color={j.color}>{j.tipo}</Pill>
                    <Pill color="gris">{j.minutos}</Pill>
                  </div>
                </div>
              </div>
              <p>{j.descripcion}</p>
              <p className="secundario etiqueta">Entrena:</p>
              <div className="jugar-entrena">
                {j.entrena.map((h) => (
                  <Pill key={h} color="azul">
                    {nombreHabilidad(h)}
                  </Pill>
                ))}
              </div>
              <Boton onClick={() => navegar(j.ruta)} aria-label={`Jugar ${j.nombre}`}>
                Jugar
              </Boton>
            </Tarjeta>
          );
        })}
      </ul>
      <section className="jugar-mas" aria-labelledby="jugar-mas-titulo">
        <h2 id="jugar-mas-titulo">Más para hacer</h2>
        <div className="jugar-mas-lista">
          <Link to="/confianza" className="jugar-mas-enlace">
            <span className="jugar-icono" aria-hidden="true"><Icono d={ICONO_CONFIANZA} /></span>
            <span>
              <strong>Juegos de confianza</strong>
              <small className="secundario">Decisiones cortas con otras personas del servicio.</small>
            </span>
          </Link>
          <Link to="/pausa" className="jugar-mas-enlace">
            <span className="jugar-icono" aria-hidden="true"><Icono d={ICONO_PAUSA} /></span>
            <span>
              <strong>Pausa activa</strong>
              <small className="secundario">Dos minutos para ti. También es parte del servicio.</small>
            </span>
          </Link>
        </div>
      </section>
    </div>
  );
}

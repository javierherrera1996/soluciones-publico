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

/** Los cuatro juegos de J (SPEC §16). Las rutas son las del contrato entre pantallas. */
export const JUEGOS: readonly TarjetaJuego[] = [
  {
    ruta: "/jugar/pregunta",
    nombre: "Pregunta del Manual",
    icono: "📘",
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
    icono: "🔍",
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
    icono: "🌡️",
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
    icono: "🧍",
    tipo: "Juego rápido",
    color: "verde",
    tono: "neutro",
    minutos: "1 min",
    descripcion: "Llegaron varias personas al punto de atención. ¿En qué orden las atiendes?",
    entrena: ["atencion_diferencial", "protocolos_atencion"],
  },
];

/** /jugar: los cuatro juegos con su tipo y lo que entrenan. */
export function JugarInicio() {
  const tituloRef = useFocoAlMontar<HTMLHeadingElement>();
  const navegar = useNavigate();
  return (
    <div className="juego-pantalla">
      <header className="juego-encabezado">
        <h1 ref={tituloRef} tabIndex={-1} className="juego-foco">
          Jugar
        </h1>
        <p className="secundario">Juegos cortos para practicar lo que pide el Manual. Elige uno y dale.</p>
      </header>
      <Tarjeta tono="morado" className="jugar-tarjeta">
        <div className="jugar-tarjeta-cabeza">
          <span className="jugar-icono" aria-hidden="true">🎧</span>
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
                  {j.icono}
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
    </div>
  );
}

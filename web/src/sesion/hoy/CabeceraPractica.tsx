import { Link } from "react-router";
import { leerMomento } from "../../juegos/logica";
import { ReelDelDia } from "../../reels/ReelDelDia";
import { MOMENTO } from "./textos";
import { MOMENTOS } from "./tipos";
import "./hoy.css";

/** «Qué tienes que hacer» en una línea, arriba de cada juego (SPEC §15.5). */
export const QUE_HACER: Record<string, string> = {
  "/jugar/pregunta": "Lee la pregunta y elige la respuesta que pide el Manual.",
  "/jugar/que-le-falto": "Lee la respuesta del colega y toca lo que le faltó.",
  "/jugar/termometro": "Elige qué decir para que el ánimo del ciudadano llegue a la meta.",
  "/jugar/la-fila": "Ordena a las personas: ¿a quién atiendes primero?",
  "/jugar/conversacion": "Responde al ciudadano como lo harías en la ventanilla.",
  "/jugar/traducelo": "Reescribe el texto en lenguaje claro.",
  "/jugar/escucha": "Escucha la escena y decide cómo seguir.",
};

/** Arriba de cada juego: qué hay que hacer y, si viene de la sesión de hoy, en qué paso va. */
export function CabeceraPractica({ pathname = "", search }: { pathname?: string; search: string }) {
  const params = new URLSearchParams(search);
  const momento = leerMomento(params.get("momento"));
  const queHacer = QUE_HACER[pathname];
  if (!momento && !queHacer) return null;
  const actual = momento ? MOMENTOS.indexOf(momento) : -1;

  return (
    <section className="practica-hoy" aria-label={momento ? "Sesión de hoy" : "Qué tienes que hacer"}>
      {momento && (
        <div className="practica-hoy-fila">
          <ol aria-label="Momentos de la sesión">
            {MOMENTOS.map((paso, i) => (
              <li key={paso} aria-current={paso === momento ? "step" : undefined} data-hecho={i < actual || undefined}>
                {MOMENTO[paso].nombre}
              </li>
            ))}
          </ol>
          <Link to="/sesion?vista=resumen" className="practica-hoy-resumen">Resumen</Link>
        </div>
      )}
      {queHacer && (
        <p className="que-hacer">
          <strong>Qué tienes que hacer:</strong> {queHacer}
        </p>
      )}
      {momento === "calentamiento" && <ReelDelDia habilidad={params.get("habilidad")} />}
    </section>
  );
}

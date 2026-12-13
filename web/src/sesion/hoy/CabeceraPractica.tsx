import { Link } from "react-router";
import { leerMomento } from "../../juegos/logica";
import { ReelDelDia } from "../../reels/ReelDelDia";
import { MOMENTO } from "./textos";
import { MOMENTOS } from "./tipos";
import "./hoy.css";

export function CabeceraPractica({ search }: { search: string }) {
  const params = new URLSearchParams(search);
  const momento = leerMomento(params.get("momento"));
  if (!momento) return null;

  return (
    <section className="practica-hoy" aria-label="Sesión de hoy">
      <div className="practica-hoy-fila">
        <ol aria-label="Momentos de la sesión">
          {MOMENTOS.map((paso) => (
            <li key={paso} aria-current={paso === momento ? "step" : undefined}>
              {MOMENTO[paso].nombre}
            </li>
          ))}
        </ol>
        <Link to="/sesion?vista=resumen" className="practica-hoy-resumen">Resumen</Link>
      </div>
      {momento === "calentamiento" && <ReelDelDia habilidad={params.get("habilidad")} />}
    </section>
  );
}

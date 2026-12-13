import { NavLink } from "react-router";
import "./pestanas.css";

const PESTANAS = [
  { ruta: "/progreso", etiqueta: "Habilidades" },
  { ruta: "/credenciales", etiqueta: "Mis credenciales" },
  { ruta: "/liga", etiqueta: "Liga" },
] as const;

/** Progreso agrupa habilidades, credenciales y liga (SPEC §15.5): cada una conserva su ruta. */
export function PestanasProgreso() {
  return (
    <nav className="pestanas-progreso" aria-label="Secciones de progreso">
      {PESTANAS.map((p) => (
        <NavLink key={p.ruta} to={p.ruta} end>
          {p.etiqueta}
        </NavLink>
      ))}
    </nav>
  );
}

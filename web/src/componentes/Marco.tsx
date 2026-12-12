import { NavLink, Outlet } from "react-router";
import { NAVEGACION } from "../sesion/rutas";
import { useSesion } from "../sesion/sesion";
import { Avatar } from "./Avatar";
import { PillRol } from "./Pill";
import "./componentes.css";

/**
 * Marco de las pantallas con sesión (SPEC §15).
 * 768 px o más: barra lateral de 260 px. Menos: una columna, cabecera corta y navegación abajo.
 */
export function Marco() {
  const { perfil, cerrarSesion } = useSesion();
  if (!perfil) return null;
  const enlaces = NAVEGACION[perfil.rol];
  const salir = () => void cerrarSesion();

  return (
    <div className="marco">
      <aside className="marco-lateral">
        <div className="marco-lateral-arriba">
          <p className="marca">Cuidadores Play</p>
          <PillRol rol={perfil.rol} />
        </div>
        <nav aria-label="Principal">
          <ul className="lateral-nav">
            {enlaces.map((enlace) => (
              <li key={enlace.ruta}>
                <NavLink to={enlace.ruta}>{enlace.etiqueta}</NavLink>
              </li>
            ))}
          </ul>
        </nav>
        <div className="lateral-persona">
          <Avatar nombre={perfil.nombre} correo={perfil.correo} />
          <div className="lateral-persona-texto">
            <strong>{perfil.nombre ?? perfil.correo}</strong>
            <button type="button" className="enlace" onClick={salir}>
              Cerrar sesión
            </button>
          </div>
        </div>
      </aside>

      <header className="marco-cabecera">
        <p className="marca">Cuidadores Play</p>
        <div className="marco-cabecera-derecha">
          <PillRol rol={perfil.rol} />
          <button type="button" className="enlace" onClick={salir}>
            Salir
          </button>
        </div>
      </header>

      <main className="marco-contenido">
        <Outlet />
      </main>

      <nav className="nav-inferior" aria-label="Principal">
        {enlaces.map((enlace) => (
          <NavLink key={enlace.ruta} to={enlace.ruta}>
            {enlace.etiqueta}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}

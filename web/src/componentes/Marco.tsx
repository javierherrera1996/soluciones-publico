import { NavLink, Outlet, useLocation } from "react-router";
import type { Rol } from "../lib/tipos";
import { InvitacionPractica } from "../confianza/InvitacionPractica";
import { CelebracionesJuego, MarcadorJuego } from "../gamificacion/Marcador";
import { Campana } from "../notificaciones/Campana";
import { CabeceraPractica } from "../sesion/hoy/CabeceraPractica";
import { NAVEGACION, type Enlace } from "../sesion/rutas";
import { useSesion } from "../sesion/sesion";
import { Avatar } from "./Avatar";
import { PillRol } from "./Pill";
import "./componentes.css";

/** Enlaces que se suman a NAVEGACION (sesion/rutas.ts) para cada rol. */
const ENLACES_EXTRA: Partial<Record<Rol, readonly Enlace[]>> = {
  usuario: [
    { ruta: "/confianza", etiqueta: "Confianza" },
    { ruta: "/jugar", etiqueta: "Jugar" },
    { ruta: "/chat", etiqueta: "Pregúntale" },
  ],
  admin: [
    { ruta: "/preguntas", etiqueta: "Preguntas" },
    { ruta: "/documentos", etiqueta: "Documentos" },
    { ruta: "/admin/aprendizaje", etiqueta: "Aprendizaje" },
    { ruta: "/admin/impacto", etiqueta: "Confianza e impacto" },
  ],
};

/**
 * Marco de las pantallas con sesión (SPEC §15).
 * 768 px o más: barra lateral de 260 px. Menos: una columna, cabecera corta y navegación abajo.
 */
export function Marco() {
  const { perfil, cerrarSesion } = useSesion();
  const ubicacion = useLocation();
  if (!perfil) return null;
  const enlaces = [...NAVEGACION[perfil.rol], ...(ENLACES_EXTRA[perfil.rol] ?? [])];
  const salir = () => void cerrarSesion();

  return (
    <div className="marco">
      <aside className="marco-lateral">
        <div className="marco-lateral-arriba">
          <p className="marca">Cuidadores Play</p>
          <PillRol rol={perfil.rol} />
          <Campana />
          {perfil.rol === "usuario" && <MarcadorJuego variante="lateral" />}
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
        <p className="lateral-animo">
          <strong>Cada acción cuenta</strong>
          <span>Construimos confianza un reto a la vez.</span>
        </p>
        <div className="lateral-persona">
          <Avatar nombre={perfil.nombre} correo={perfil.correo} />
          <div className="lateral-persona-texto">
            <strong>{perfil.nombre ?? perfil.correo}</strong>
            <button type="button" className="enlace" onClick={salir}>
              Cerrar sesión
            </button>
          </div>
        </div>
        <p className="lateral-pie">Bogotá · Servicio</p>
      </aside>

      <header className="marco-cabecera">
        <p className="marca">Cuidadores Play</p>
        <div className="marco-cabecera-derecha">
          {perfil.rol === "usuario" && <MarcadorJuego variante="cabecera" />}
          <Campana />
          <PillRol rol={perfil.rol} />
          <button type="button" className="enlace" onClick={salir}>
            Salir
          </button>
        </div>
      </header>

      <main className="marco-contenido">
        {perfil.rol === "usuario" && ubicacion.pathname.startsWith("/jugar/") && (
          <CabeceraPractica search={ubicacion.search} />
        )}
        <Outlet />
      </main>
      {perfil.rol === "usuario" && <CelebracionesJuego />}

      <nav
        className="nav-inferior"
        aria-label="Principal"
        style={{ gridTemplateColumns: `repeat(${enlaces.length}, minmax(0, 1fr))` }}
      >
        {enlaces.map((enlace) => (
          <NavLink key={enlace.ruta} to={enlace.ruta}>
            {enlace.etiqueta}
          </NavLink>
        ))}
      </nav>
      {perfil.rol === "usuario" && <InvitacionPractica />}
    </div>
  );
}

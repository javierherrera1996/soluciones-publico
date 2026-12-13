import { NavLink, Outlet, useLocation } from "react-router";
import type { Rol } from "../lib/tipos";
import { InvitacionPractica } from "../confianza/InvitacionPractica";
import { CelebracionesJuego, MarcadorJuego } from "../gamificacion/Marcador";
import { Campana } from "../notificaciones/Campana";
import { CabeceraPractica } from "../sesion/hoy/CabeceraPractica";
import { enlaceActivo, NAVEGACION, type Enlace } from "../sesion/rutas";
import { useSesion } from "../sesion/sesion";
import { Avatar } from "./Avatar";
import { clases } from "./clases";
import { Marca } from "./Marca";
import { PillRol } from "./Pill";
import "./componentes.css";

/** Enlaces que se suman a NAVEGACION (sesion/rutas.ts) para cada rol. El usuario ya tiene sus 5 destinos ahí. */
const ENLACES_EXTRA: Partial<Record<Rol, readonly Enlace[]>> = {
  admin: [
    { ruta: "/preguntas", etiqueta: "Preguntas" },
    { ruta: "/documentos", etiqueta: "Documentos" },
    { ruta: "/admin/aprendizaje", etiqueta: "Aprendizaje" },
    { ruta: "/admin/impacto", etiqueta: "Confianza e impacto" },
  ],
};

/**
 * Marco de las pantallas con sesión (SPEC §15.5).
 * 768 px o más: barra lateral de 280 px con logo, marcador compacto, los destinos y abajo Perfil y salir.
 * Menos: cabecera corta y una sola fila de 5 destinos abajo. El admin conserva su menú de siempre.
 */
export function Marco() {
  const { perfil, cerrarSesion } = useSesion();
  const ubicacion = useLocation();
  if (!perfil) return null;
  const esUsuario = perfil.rol === "usuario";
  const enlaces = [...NAVEGACION[perfil.rol], ...(ENLACES_EXTRA[perfil.rol] ?? [])];
  // En escritorio, Perfil del usuario va abajo con su avatar; arriba quedan los 4 destinos de práctica.
  const enlacesLaterales = esUsuario ? enlaces.filter((e) => e.ruta !== "/perfil") : enlaces;
  const salir = () => void cerrarSesion();
  const claseEnlace = (enlace: Enlace) => () =>
    clases(enlaceActivo(enlace, ubicacion.pathname, ubicacion.search) && "active");
  const enlace = (e: Enlace) => (
    <NavLink key={e.ruta} to={e.destino ?? e.ruta} className={claseEnlace(e)}>
      {e.etiqueta}
    </NavLink>
  );

  return (
    <div className={clases("marco", esUsuario && "marco-usuario")}>
      <aside className="marco-lateral">
        <div className="marco-lateral-arriba">
          <Marca />
          {!esUsuario && <PillRol rol={perfil.rol} />}
          {!esUsuario && <Campana />}
          {esUsuario && <MarcadorJuego variante="lateral" />}
        </div>
        <nav aria-label="Principal">
          <ul className="lateral-nav">
            {enlacesLaterales.map((e) => (
              <li key={e.ruta}>{enlace(e)}</li>
            ))}
          </ul>
        </nav>
        {!esUsuario && (
          <p className="lateral-animo">
            <strong>Cada acción cuenta</strong>
            <span>Construimos confianza un reto a la vez.</span>
          </p>
        )}
        <div className="lateral-persona">
          <Avatar nombre={perfil.nombre} correo={perfil.correo} />
          <div className="lateral-persona-texto">
            {esUsuario ? (
              <NavLink to="/perfil" className="lateral-persona-perfil" aria-label={`Perfil de ${perfil.nombre ?? perfil.correo}`}>
                <strong>{perfil.nombre ?? perfil.correo}</strong>
                <small>Ver mi perfil</small>
              </NavLink>
            ) : (
              <strong>{perfil.nombre ?? perfil.correo}</strong>
            )}
            <button type="button" className="enlace" onClick={salir}>
              Cerrar sesión
            </button>
          </div>
        </div>
        {!esUsuario && <p className="lateral-pie">Bogotá · Servicio</p>}
      </aside>

      <header className="marco-cabecera">
        <Marca />
        <div className="marco-cabecera-derecha">
          {esUsuario && <MarcadorJuego variante="cabecera" />}
          <Campana />
          {!esUsuario && <PillRol rol={perfil.rol} />}
          {!esUsuario && (
            <button type="button" className="enlace" onClick={salir}>
              Salir
            </button>
          )}
        </div>
      </header>

      <main className="marco-contenido">
        {esUsuario && (
          <div className="marco-utilidades">
            <Campana />
          </div>
        )}
        {esUsuario && ubicacion.pathname.startsWith("/jugar/") && (
          <CabeceraPractica pathname={ubicacion.pathname} search={ubicacion.search} />
        )}
        <Outlet />
      </main>
      {esUsuario && <CelebracionesJuego />}

      <nav
        className="nav-inferior"
        aria-label="Principal"
        style={{ gridTemplateColumns: `repeat(${enlaces.length}, minmax(0, 1fr))` }}
      >
        {enlaces.map(enlace)}
      </nav>
      {esUsuario && <InvitacionPractica />}
    </div>
  );
}

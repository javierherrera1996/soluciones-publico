import { Link } from "react-router";
import { Avatar } from "../componentes/Avatar";
import { Boton } from "../componentes/Boton";
import { LimiteError } from "../componentes/LimiteError";
import { PillRol } from "../componentes/Pill";
import { SelectorTema } from "../componentes/SelectorTema";
import { Tarjeta } from "../componentes/Tarjeta";
import { PreferenciasAvisos } from "../notificaciones/PreferenciasAvisos";
import { AutorizacionDatos } from "../onboarding/AutorizacionDatos";
import { ResumenJuego } from "../practica/ResumenJuego";
import { useSesion } from "../sesion/sesion";
import { ControlSonidos } from "../sonidos/ControlSonidos";
import "../sesion/hoy/hoy.css";
import "./paginas.css";

/** 07 · Perfil (usuario): persona y entidad (GET /v1/yo), racha y XP (GET /v1/juego). El dominio y los ajustes llegan después. */
export function Perfil() {
  const { perfil, cerrarSesion } = useSesion();
  if (!perfil) return null;

  return (
    <div className="pagina">
      <header className="pagina-encabezado">
        <h1>Perfil</h1>
      </header>
      <div className="perfil-columnas">
        <Tarjeta className="perfil-persona" aria-label="Tus datos">
          <Avatar nombre={perfil.nombre} correo={perfil.correo} tamano={64} />
          <div className="perfil-datos">
            <h2>{perfil.nombre ?? perfil.correo}</h2>
            <p className="secundario">{perfil.correo}</p>
            <p className="secundario">{perfil.entidad ?? "Sin entidad registrada"}</p>
            <PillRol rol={perfil.rol} />
          </div>
        </Tarjeta>
        <LimiteError titulo="No pudimos mostrar tu progreso">
          <ResumenJuego />
        </LimiteError>
      </div>
      <Tarjeta aria-label="Apariencia">
        <SelectorTema />
      </Tarjeta>
      <Tarjeta aria-label="Sonidos">
        <ControlSonidos />
      </Tarjeta>
      <PreferenciasAvisos />
      <Tarjeta tono="azul">
        <h2>Insignias y constancia</h2>
        <p>Consulta los reconocimientos que has ganado con tu práctica.</p>
        <Link to="/credenciales" className="sesion-enlace">Mis credenciales</Link>
      </Tarjeta>
      <AutorizacionDatos />
      <div className="pagina-acciones">
        <Boton variante="secundario" onClick={() => void cerrarSesion()}>
          Cerrar sesión
        </Boton>
      </div>
    </div>
  );
}

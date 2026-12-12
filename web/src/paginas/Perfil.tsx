import { Avatar } from "../componentes/Avatar";
import { Boton } from "../componentes/Boton";
import { LimiteError } from "../componentes/LimiteError";
import { PillRol } from "../componentes/Pill";
import { Tarjeta } from "../componentes/Tarjeta";
import { ResumenJuego } from "../practica/ResumenJuego";
import { useSesion } from "../sesion/sesion";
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
      <Tarjeta tono="azul">
        <h2>Muy pronto</h2>
        <p>Tu dominio por habilidad y tus ajustes van a aparecer aquí.</p>
      </Tarjeta>
      <div className="pagina-acciones">
        <Boton variante="secundario" onClick={() => void cerrarSesion()}>
          Cerrar sesión
        </Boton>
      </div>
    </div>
  );
}

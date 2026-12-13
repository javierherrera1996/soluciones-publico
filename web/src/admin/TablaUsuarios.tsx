import { Avatar } from "../componentes/Avatar";
import { Pill, PillRol } from "../componentes/Pill";
import { textoRacha, textoUltimaPractica } from "./formato";
import type { UsuarioAdmin } from "./tipos";

type Props = {
  usuarios: UsuarioAdmin[];
  /** id del perfil de quien mira: su fila no ofrece cambiar su propio rol. */
  idActual: string | undefined;
  alCambiarRol: (usuario: UsuarioAdmin, boton: HTMLButtonElement) => void;
  /** Para pruebas. */
  hoy?: Date;
};

/**
 * Una sola tabla para los dos tamaños: en computador se ve como tabla y en celular cada fila
 * es una tarjeta (admin.css). Los roles ARIA explícitos mantienen la tabla aunque cambie su display.
 */
export function TablaUsuarios({ usuarios, idActual, alCambiarRol, hoy }: Props) {
  return (
    <div className="usuarios-tabla-marco">
      <table className="usuarios-tabla" role="table">
        <caption className="solo-lector">Personas con su entidad, rol, racha y última práctica</caption>
        <thead role="rowgroup">
          <tr role="row">
            <th scope="col" role="columnheader">
              Persona
            </th>
            <th scope="col" role="columnheader">
              Entidad
            </th>
            <th scope="col" role="columnheader">
              Rol
            </th>
            <th scope="col" role="columnheader">
              Racha
            </th>
            <th scope="col" role="columnheader">
              Última práctica
            </th>
            <th scope="col" role="columnheader">
              <span className="solo-lector">Acciones</span>
            </th>
          </tr>
        </thead>
        <tbody role="rowgroup">
          {usuarios.map((usuario) => (
            <FilaUsuario
              key={usuario.perfil.id}
              usuario={usuario}
              esActual={usuario.perfil.id === idActual}
              alCambiarRol={alCambiarRol}
              hoy={hoy}
            />
          ))}
        </tbody>
      </table>
    </div>
  );
}

type PropsFila = {
  usuario: UsuarioAdmin;
  esActual: boolean;
  alCambiarRol: Props["alCambiarRol"];
  hoy?: Date;
};

function FilaUsuario({ usuario, esActual, alCambiarRol, hoy }: PropsFila) {
  const { perfil, racha, ultima_practica } = usuario;
  const nombre = perfil.nombre ?? perfil.correo;
  const textoDeRacha = textoRacha(racha);

  return (
    <tr role="row" className="usuarios-fila">
      <td role="cell" className="usuarios-celda-persona">
        <div className="usuarios-persona">
          <Avatar nombre={perfil.nombre} correo={perfil.correo} />
          <div className="usuarios-persona-texto">
            <span className="usuarios-nombre">
              <strong>{nombre}</strong>
              {esActual && <Pill color="gris">Tú</Pill>}
            </span>
            {perfil.nombre && <span className="usuarios-correo">{perfil.correo}</span>}
          </div>
        </div>
      </td>
      <td role="cell" className="usuarios-celda-entidad">
        {perfil.entidad ?? <span className="usuarios-apagado">Sin entidad</span>}
        {perfil.rol === "usuario" && usuario.registro_completo !== undefined && (
          <span className="usuarios-registro">
            <span className="solo-lector">Registro: </span>
            {usuario.registro_completo ? (
              <Pill color="verde">✓ Registro completo</Pill>
            ) : (
              <Pill color="naranja">Registro pendiente</Pill>
            )}
          </span>
        )}
      </td>
      <td role="cell" className="usuarios-celda-rol">
        <PillRol rol={perfil.rol} />
      </td>
      <td role="cell" className="usuarios-celda-racha">
        <span className="usuarios-etiqueta" aria-hidden="true">
          Racha
        </span>
        {textoDeRacha ?? (
          <span>
            <span aria-hidden="true">—</span>
            <span className="solo-lector">Sin racha</span>
          </span>
        )}
      </td>
      <td role="cell" className="usuarios-celda-ultima">
        <span className="usuarios-etiqueta" aria-hidden="true">
          Última práctica
        </span>
        {ultima_practica ? (
          <time dateTime={ultima_practica}>{textoUltimaPractica(ultima_practica, hoy)}</time>
        ) : (
          <span>Nunca</span>
        )}
      </td>
      <td role="cell" className="usuarios-celda-accion">
        {esActual ? (
          <span className="usuarios-apagado">Es tu cuenta</span>
        ) : (
          <button
            type="button"
            className="enlace usuarios-cambiar"
            aria-label={`Cambiar rol de ${nombre}`}
            aria-haspopup="dialog"
            onClick={(evento) => alCambiarRol(usuario, evento.currentTarget)}
          >
            Cambiar rol
          </button>
        )}
      </td>
    </tr>
  );
}

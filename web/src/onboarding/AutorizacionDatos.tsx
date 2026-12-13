import { useNavigate } from "react-router";
import { Tarjeta } from "../componentes/Tarjeta";
import { useSesion } from "../sesion/sesion";
import { CANALES, guardarBienvenida, reiniciarBienvenida } from "./almacen";
import { useBienvenida } from "./useBienvenida";
import "./onboarding.css";

const fecha = (iso: string) => new Date(iso).toLocaleDateString("es-CO", { day: "numeric", month: "long", year: "numeric" });

/**
 * Bloque de Perfil: autorización de tratamiento de datos (Ley 1581 de 2012), que queda pendiente si la persona saltó
 * la bienvenida, y el botón «Ver de nuevo la bienvenida» (para repetir la demo).
 */
export function AutorizacionDatos() {
  const { perfil } = useSesion();
  const navegar = useNavigate();
  const datos = useBienvenida(perfil?.id ?? "");
  if (!perfil || perfil.rol !== "usuario") return null;

  const canal = CANALES.find((c) => c.valor === datos.canal)?.etiqueta;

  return (
    <Tarjeta className="autorizacion-datos" aria-label="Autorización de datos">
      <h2>Autorización de datos</h2>
      {datos.autorizado_en ? (
        <p className="secundario">
          <span className="autorizacion-estado autorizacion-ok">Autorizada</span> el {fecha(datos.autorizado_en)}. Tus datos
          se usan solo para tu práctica y para resultados agregados; nunca para evaluarte.
        </p>
      ) : (
        <p className="secundario">
          <span className="autorizacion-estado autorizacion-pendiente">Pendiente</span> Aún no autorizas el tratamiento de
          tus datos personales (Ley 1581 de 2012).
        </p>
      )}
      {(datos.entidad || canal) && (
        <p className="secundario">
          {[datos.entidad, canal && `Canal ${canal.toLowerCase()}`].filter(Boolean).join(" · ")}
        </p>
      )}
      <div className="autorizacion-acciones">
        {datos.autorizado_en ? (
          <button type="button" className="boton-pequeno" onClick={() => guardarBienvenida(perfil.id, { autorizado_en: null })}>
            Retirar autorización
          </button>
        ) : (
          <button
            type="button"
            className="boton-pequeno boton-pequeno-principal"
            onClick={() => guardarBienvenida(perfil.id, { autorizado_en: new Date().toISOString() })}
          >
            Autorizo el tratamiento de mis datos
          </button>
        )}
        <button
          type="button"
          className="boton-pequeno"
          onClick={() => {
            reiniciarBienvenida(perfil.id);
            navegar("/sesion");
          }}
        >
          Ver de nuevo la bienvenida
        </button>
      </div>
    </Tarjeta>
  );
}

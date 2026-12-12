import { Link } from "react-router";
import { Tarjeta } from "../componentes/Tarjeta";
import { plural } from "./formato";
import { useUsuarios } from "./usuarios";
import "./admin.css";

/** Tarjeta del panel (A1) que lleva a «Personas» (/usuarios) con el conteo por rol. Usa la misma consulta que la lista. */
export function AccesoPersonas() {
  const lista = useUsuarios({ rol: null, q: "" });
  const conteo = lista.data?.conteo;

  return (
    <Tarjeta tono="morado" className="acceso-personas" aria-labelledby="acceso-personas-titulo">
      <h2 id="acceso-personas-titulo">Personas</h2>
      {conteo ? (
        <>
          <dl className="acceso-personas-cifras">
            <div>
              <dt>{conteo.usuario === 1 ? "usuario" : "usuarios"}</dt>
              <dd>{conteo.usuario}</dd>
            </div>
            <div>
              <dt>{conteo.admin === 1 ? "admin" : "admins"}</dt>
              <dd>{conteo.admin}</dd>
            </div>
          </dl>
          <p className="secundario">{plural(conteo.todos, "persona en total", "personas en total")}. Mira quién entra y cambia su rol.</p>
        </>
      ) : (
        <p className="secundario" role={lista.isPending ? "status" : undefined}>
          {lista.isPending ? "Contando personas…" : "Mira quién entra y cambia su rol."}
        </p>
      )}
      <Link to="/usuarios" className="boton boton-secundario acceso-personas-enlace">
        Ver personas y roles
      </Link>
    </Tarjeta>
  );
}

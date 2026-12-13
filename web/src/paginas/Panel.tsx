import { AccesoPersonas } from "../admin/AccesoPersonas";
import { ClienteQueryDeRespaldo } from "../admin/ClienteQueryDeRespaldo";
import { Tarjeta } from "../componentes/Tarjeta";
import { MedidorUso } from "../componentes/uso-ia/MedidorUso";
import { nombreDePila } from "../lib/nombres";
import { useSesion } from "../sesion/sesion";
import "../admin/admin.css";
import "./paginas.css";

/** A1 · Panel (admin). Por ahora, el acceso a «Personas»; los indicadores llegan en el sprint 3 (GET /v1/panel/resumen). */
export function Panel() {
  const { perfil } = useSesion();
  return (
    <div className="pagina">
      <header className="pagina-encabezado">
        <h1>Panel</h1>
      </header>
      <div className="panel-fila">
        <ClienteQueryDeRespaldo>
          <AccesoPersonas />
          <MedidorUso />
        </ClienteQueryDeRespaldo>
        <Tarjeta tono="azul">
          <h2>Muy pronto</h2>
          <p>
            Hola, {nombreDePila(perfil?.nombre, perfil?.correo)}. Aquí vas a ver cuánto practican los equipos y qué
            habilidades necesitan refuerzo.
          </p>
        </Tarjeta>
      </div>
    </div>
  );
}

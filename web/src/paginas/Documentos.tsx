import { ClienteQueryDeRespaldo } from "../admin/ClienteQueryDeRespaldo";
import { EstadoCargando, EstadoError, EstadoVacio } from "../componentes/EstadoSeccion";
import { MENSAJE_DEMO, useDocumentos } from "../documentos/consultas";
import { FormularioDocumento } from "../documentos/FormularioDocumento";
import { TarjetaDocumento } from "../documentos/TarjetaDocumento";
import { useSesion } from "../sesion/sesion";
import "../admin/admin.css";
import "../documentos/documentos.css";

/** A4 · Documentos (admin): de un documento a preguntas con IA (SPEC §5.1 y §7, HAC-27). */
export function Documentos() {
  return (
    <ClienteQueryDeRespaldo>
      <PaginaDocumentos />
    </ClienteQueryDeRespaldo>
  );
}

function PaginaDocumentos() {
  const { perfil } = useSesion();
  const esDemo = Boolean(perfil?.es_demo);
  const lista = useDocumentos();

  let contenido;
  if (lista.isPending) {
    contenido = <EstadoCargando texto="Cargando documentos…" />;
  } else if (lista.isError) {
    contenido = (
      <EstadoError
        titulo="No pudimos cargar los documentos"
        mensaje={lista.error.message}
        alReintentar={() => void lista.refetch()}
        reintentando={lista.isFetching}
      />
    );
  } else if (lista.data.documentos.length === 0) {
    contenido = (
      <EstadoVacio titulo="Todavía no hay documentos">
        <p className="secundario">Sube un protocolo, una circular o un manual y la IA propondrá preguntas.</p>
      </EstadoVacio>
    );
  } else {
    contenido = (
      <ul className="documentos-lista">
        {lista.data.documentos.map((documento) => (
          <TarjetaDocumento key={documento.id} documento={documento} esDemo={esDemo} />
        ))}
      </ul>
    );
  }

  return (
    <div className="documentos">
      <header className="documentos-encabezado">
        <h1>Documentos</h1>
        <p className="secundario">
          Sube un texto sobre atención a la ciudadanía y la IA propone preguntas de verdadero o falso y de opción
          múltiple, cada una con la cita del documento. Quedan en borrador hasta que alguien las revise y las apruebe.
        </p>
        {esDemo && <p className="documentos-aviso documentos-aviso-info">{MENSAJE_DEMO}</p>}
      </header>

      <FormularioDocumento esDemo={esDemo} />

      <section className="documentos-seccion" aria-labelledby="documentos-subidos" aria-busy={lista.isFetching}>
        <h2 id="documentos-subidos">Documentos subidos</h2>
        {contenido}
      </section>
    </div>
  );
}

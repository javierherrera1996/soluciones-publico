import { useState } from "react";
import { Link } from "react-router";
import { plural } from "../admin/formato";
import { Boton } from "../componentes/Boton";
import { Pill, type ColorPill } from "../componentes/Pill";
import { Tarjeta } from "../componentes/Tarjeta";
import { mensajeErrorDocumentos, RUTA_BORRADORES_IA, useGenerarPreguntas } from "./consultas";
import type { Documento, EstadoDocumento } from "./tipos";

const ESTADO: Record<EstadoDocumento, { texto: string; color: ColorPill }> = {
  listo: { texto: "Listo", color: "verde" },
  procesando: { texto: "Procesando", color: "azul" },
  error: { texto: "Error", color: "naranja" },
};

/** «12 dic 2026, 3:30 p. m.» en la hora del navegador. Si la fecha no se puede leer, tal cual. */
export function textoFecha(iso: string): string {
  const fecha = new Date(iso);
  if (Number.isNaN(fecha.getTime())) return iso;
  return new Intl.DateTimeFormat("es-CO", { dateStyle: "medium", timeStyle: "short" }).format(fecha);
}

type Props = { documento: Documento; esDemo: boolean };

/** Un documento de la lista: estado, preguntas generadas y el botón «Generar preguntas» (unos 30 segundos). */
export function TarjetaDocumento({ documento, esDemo }: Props) {
  const generar = useGenerarPreguntas();
  const [nuevas, setNuevas] = useState<number | null>(null);
  const generando = generar.isPending;
  const estado = ESTADO[documento.estado] ?? ESTADO.listo;
  const idTitulo = `documento-${documento.id}`;

  function alGenerar() {
    if (esDemo || generando) return;
    setNuevas(null);
    const antes = documento.preguntas_generadas;
    generar.mutate(documento, {
      onSuccess: (actualizado) => setNuevas(actualizado.estado === "listo" ? actualizado.preguntas_generadas - antes : null),
    });
  }

  const errorDocumento = !generando && documento.estado === "error" ? documento.error : null;
  const errorSolicitud = generar.isError ? mensajeErrorDocumentos(generar.error, esDemo) : null;

  return (
    <Tarjeta como="li" className="documento" aria-labelledby={idTitulo} aria-busy={generando}>
      <div className="documento-cabecera">
        <h3 id={idTitulo}>{documento.titulo}</h3>
        <Pill color={estado.color}>{estado.texto}</Pill>
      </div>
      <p className="secundario">
        Subido el {textoFecha(documento.creado)} ·{" "}
        {plural(documento.preguntas_generadas, "pregunta generada", "preguntas generadas")}
      </p>

      <div role="status" aria-live="polite" className="documentos-zona-aviso">
        {generando && (
          <p className="documentos-aviso documentos-aviso-info">
            La IA está leyendo el documento y escribiendo preguntas. Tarda unos 30 segundos; no cierres esta página.
          </p>
        )}
        {nuevas !== null && nuevas > 0 && (
          <p className="documentos-aviso documentos-aviso-ok">
            ¡Listo! La IA propuso {plural(nuevas, "pregunta nueva", "preguntas nuevas")}. Quedan en borrador hasta que
            alguien las revise.
          </p>
        )}
      </div>
      {(errorDocumento || errorSolicitud) && (
        <p className="documentos-aviso documentos-aviso-error" role="alert">
          {errorSolicitud ?? errorDocumento}
        </p>
      )}

      <div className="documento-acciones">
        <Boton onClick={alGenerar} disabled={esDemo || generando} aria-busy={generando}>
          {generando ? "Generando preguntas…" : "Generar preguntas"}
        </Boton>
        {documento.preguntas_generadas > 0 && !generando && (
          <Link to={RUTA_BORRADORES_IA} className="documento-enlace">
            Revisar las preguntas en borrador
          </Link>
        )}
      </div>
    </Tarjeta>
  );
}

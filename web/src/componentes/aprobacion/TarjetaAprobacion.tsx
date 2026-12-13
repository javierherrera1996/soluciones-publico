import { Boton } from "../Boton";
import type { PreguntaAdmin } from "../../preguntas/tipos";
import "./aprobacion.css";

type Props = {
  pregunta: PreguntaAdmin;
  /** Qué decisión se está guardando ahora, para el texto del botón. */
  guardando: "aprobada" | "descartada" | null;
  ocupado: boolean;
  bloqueada?: boolean;
  error?: string | null;
  alAprobar: () => void;
  alRechazar: () => void;
  alEditar: (boton: HTMLButtonElement) => void;
};

/**
 * Tarjeta de aprobación («Approval Card») para una pregunta que propuso la IA: el enunciado, las opciones con la
 * correcta marcada (en texto, no solo color), la cita y tres acciones: Aprobar, Rechazar y Editar. Reutiliza los
 * manejadores de la página de preguntas. Sin cita verificada, no se puede aprobar.
 */
export function TarjetaAprobacion({ pregunta, guardando, ocupado, bloqueada = false, error, alAprobar, alRechazar, alEditar }: Props) {
  const idTitulo = `aprobacion-${pregunta.id}`;
  const idSinCita = `${idTitulo}-sin-cita`;
  const fuente = pregunta.fuentes[0];
  return (
    <article className="aprobacion" aria-labelledby={idTitulo}>
      <header className="aprobacion-cabeza">
        <span className="aprobacion-origen">Propuesta por la IA</span>
        <span className={pregunta.cita_verificada ? "aprobacion-cita aprobacion-cita--ok" : "aprobacion-cita aprobacion-cita--falta"}>
          {pregunta.cita_verificada ? "✓ Cita verificada" : "⚠ Sin cita verificada"}
        </span>
      </header>
      <h3 id={idTitulo} className="aprobacion-enunciado">
        {pregunta.enunciado}
      </h3>
      <ol className="aprobacion-opciones" type="A">
        {pregunta.opciones.map((o, i) => (
          <li key={i} className={i === pregunta.correcta ? "aprobacion-correcta" : undefined}>
            {o}
            {i === pregunta.correcta && <strong className="aprobacion-marca"> · Correcta</strong>}
          </li>
        ))}
      </ol>
      {fuente?.texto && (
        <blockquote className="aprobacion-fuente">
          «{fuente.texto}»<span className="secundario"> · {fuente.referencia}</span>
        </blockquote>
      )}
      {!pregunta.cita_verificada && (
        <p id={idSinCita} className="aprobacion-aviso">
          La cita no aparece tal cual en su documento. Edítala antes de aprobar.
        </p>
      )}
      <div className="aprobacion-acciones">
        <Boton
          onClick={alAprobar}
          disabled={ocupado || bloqueada || !pregunta.cita_verificada}
          aria-busy={guardando === "aprobada"}
          aria-describedby={!pregunta.cita_verificada ? idSinCita : undefined}
        >
          {guardando === "aprobada" ? "Aprobando…" : "Aprobar"}
        </Boton>
        <Boton variante="secundario" onClick={alRechazar} disabled={ocupado || bloqueada} aria-busy={guardando === "descartada"}>
          {guardando === "descartada" ? "Rechazando…" : "Rechazar"}
        </Boton>
        <Boton variante="secundario" onClick={(e) => alEditar(e.currentTarget)} disabled={ocupado || bloqueada} aria-haspopup="dialog">
          Editar
        </Boton>
      </div>
      {error && (
        <p className="aprobacion-error" role="alert">
          {error}
        </p>
      )}
    </article>
  );
}

import { useId } from "react";
import { Esqueleto } from "../esqueleto/Esqueleto";
import { useUsoIaHoy, type UsoIaHoy } from "./consultas";
import "./medidor-uso.css";

const NOMBRE_TAREA: Record<string, string> = {
  chat: "Pregúntale a la IA",
  conversacion: "Conversación",
  traducelo_claro: "Tradúcelo claro",
  traducelo: "Tradúcelo claro",
  documentos: "Creador de preguntas",
};

const usd = new Intl.NumberFormat("es-CO", { style: "currency", currency: "USD", minimumFractionDigits: 2, maximumFractionDigits: 2 });

export type NivelUso = "normal" | "alto" | "agotado";

/** Normal hasta el 75 %, alto hasta el 100 % y agotado desde ahí (la IA deja de responder). */
export function nivelUso(gasto: number, tope: number): NivelUso {
  if (tope <= 0 || gasto >= tope) return "agotado";
  return gasto / tope >= 0.75 ? "alto" : "normal";
}

const TEXTO_NIVEL: Record<NivelUso, string> = {
  normal: "Dentro del tope",
  alto: "Cerca del tope",
  agotado: "Tope alcanzado: la IA no responde hasta mañana",
};

/** Medidor de uso («Usage Meter»): el gasto en IA de hoy frente al tope diario, con el desglose por tarea. */
export function MedidorUso() {
  const consulta = useUsoIaHoy();
  if (consulta.isPending) return <Esqueleto texto="Cargando el gasto en IA de hoy…" forma="tabla" cuantos={2} />;
  if (consulta.isError) {
    return (
      <section className="tarjeta medidor-uso" aria-label="Gasto en IA de hoy">
        <h2>Gasto en IA de hoy</h2>
        <p className="secundario">No pudimos leer el gasto. Intenta de nuevo en un momento.</p>
      </section>
    );
  }
  return <TarjetaMedidor uso={consulta.data} />;
}

export function TarjetaMedidor({ uso }: { uso: UsoIaHoy }) {
  const idTitulo = useId();
  const nivel = nivelUso(uso.gasto_usd, uso.tope_usd);
  const porcentaje = uso.tope_usd > 0 ? Math.min(100, Math.round((uso.gasto_usd / uso.tope_usd) * 100)) : 100;
  const maximo = Math.max(...uso.por_tarea.map((t) => t.gasto_usd), 0.0001);
  return (
    <section className={`tarjeta medidor-uso medidor-uso--${nivel}`} aria-labelledby={idTitulo}>
      <div className="medidor-uso-cabeza">
        <h2 id={idTitulo}>Gasto en IA de hoy</h2>
        <span className="medidor-uso-estado">{TEXTO_NIVEL[nivel]}</span>
      </div>
      <p className="medidor-uso-cifra">
        <strong>{usd.format(uso.gasto_usd)}</strong>
        <span className="secundario"> de {usd.format(uso.tope_usd)} · {uso.llamadas} llamadas</span>
      </p>
      <div
        className="medidor-uso-barra"
        role="meter"
        aria-label="Gasto de hoy frente al tope diario"
        aria-valuemin={0}
        aria-valuemax={uso.tope_usd}
        aria-valuenow={Math.min(uso.gasto_usd, uso.tope_usd)}
        aria-valuetext={`${usd.format(uso.gasto_usd)} de ${usd.format(uso.tope_usd)} (${porcentaje} %)`}
      >
        <span style={{ width: `${porcentaje}%` }} />
      </div>
      <p className="secundario medidor-uso-pie">{porcentaje} % del tope diario. Se reinicia a la medianoche (hora de Bogotá).</p>
      {uso.por_tarea.length > 0 && (
        <table className="medidor-uso-tabla">
          <caption className="medidor-uso-lector">Gasto por tarea</caption>
          <thead>
            <tr>
              <th scope="col">Tarea</th>
              <th scope="col">Llamadas</th>
              <th scope="col">Gasto</th>
            </tr>
          </thead>
          <tbody>
            {uso.por_tarea.map((t) => (
              <tr key={t.tarea}>
                <th scope="row">
                  {NOMBRE_TAREA[t.tarea] ?? t.tarea}
                  <span className="medidor-uso-mini" aria-hidden="true">
                    <span style={{ width: `${Math.round((t.gasto_usd / maximo) * 100)}%` }} />
                  </span>
                </th>
                <td>{t.llamadas}</td>
                <td>{usd.format(t.gasto_usd)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}

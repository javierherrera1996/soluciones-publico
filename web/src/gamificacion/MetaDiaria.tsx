import { clases } from "../componentes/clases";
import { NOMBRE_MOMENTO, type GamificacionEstado } from "./tipos";
import "./gamificacion.css";

type Meta = GamificacionEstado["meta_diaria"];

/** Anillo de 3 tramos con «hechos/3» en el centro. */
export function AnilloMeta({ meta, lado = 52 }: { meta: Meta; lado?: number }) {
  const r = 22;
  const largo = 2 * Math.PI * r;
  const avance = Math.min(meta.hechos / meta.total, 1);
  return (
    <svg className="meta-anillo" width={lado} height={lado} viewBox="0 0 56 56" aria-hidden="true">
      <circle className="meta-pista" cx="28" cy="28" r={r} />
      <circle
        className="meta-tramo"
        cx="28"
        cy="28"
        r={r}
        strokeDasharray={largo}
        strokeDashoffset={largo * (1 - avance)}
        transform="rotate(-90 28 28)"
        style={{ opacity: meta.hechos === 0 ? 0 : 1 }}
      />
      <text x="28" y="33" textAnchor="middle">
        {meta.hechos}/{meta.total}
      </text>
    </svg>
  );
}

/** Meta diaria: completar los tres momentos de la sesión de hoy. Cada momento dice en texto si está hecho. */
export function MetaDiaria({ meta, recienCumplida = false }: { meta: Meta; recienCumplida?: boolean }) {
  return (
    <div className={clases("meta", recienCumplida && "meta-cumplida")}>
      <div className="meta-cabeza">
        <AnilloMeta meta={meta} />
        <div>
          <strong>{meta.cumplida ? "¡Meta de hoy cumplida!" : "Meta de hoy"}</strong>
          <p className="secundario">
            {meta.cumplida
              ? "Hiciste los tres momentos de la sesión."
              : `Llevas ${meta.hechos} de ${meta.total} momentos de la sesión.`}
          </p>
        </div>
      </div>
      <ul className="meta-momentos" aria-label="Momentos de hoy">
        {meta.momentos.map(({ momento, hecho }) => (
          <li key={momento} className={clases("meta-momento", hecho && "meta-momento-hecho")}>
            <span aria-hidden="true">{hecho ? "✓" : "○"}</span>
            {NOMBRE_MOMENTO[momento]}
            <span className="g-solo-lector">{hecho ? ": hecho" : ": pendiente"}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

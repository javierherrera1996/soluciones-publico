import { Pill } from "../componentes/Pill";
import { Tarjeta } from "../componentes/Tarjeta";
import { numero } from "./Graficas";
import { PEQUENO, type IndicadorOficial } from "./tipos";
import "./panel.css";

const ESTADO = {
  dato_real: { texto: "Dato real", color: "verde" },
  sinteticos: { texto: "Datos sintéticos de demostración", color: "naranja" },
  pendiente: { texto: "Pendiente de medir", color: "gris" },
} as const;

function valor(i: IndicadorOficial): string {
  if (i.estado === "pendiente") return "Sin datos aún";
  if (i.pequeno || i.valor === null) return PEQUENO;
  if (i.unidad === "puntos") return `${i.valor > 0 ? "+" : ""}${numero(i.valor, 2)} puntos`;
  return `${numero(i.valor, i.valor % 1 === 0 ? 0 : 1)} %`;
}

/** Los 4 indicadores oficiales del reto («Métricas oficiales de apropiación e impacto»), arriba del panel. */
export function IndicadoresOficiales({ indicadores }: { indicadores: IndicadorOficial[] }) {
  return (
    <section className="indicadores aprendizaje-ancho" aria-labelledby="titulo-indicadores">
      <h2 id="titulo-indicadores">Indicadores oficiales del reto</h2>
      <ul className="indicadores-fila">
        {indicadores.map((i) => {
          const estado = ESTADO[i.estado];
          const v = valor(i);
          return (
            <Tarjeta key={i.id} como="li" className="tile indicador">
              <span className="tile-etiqueta">{i.nombre}</span>
              <span className={v === PEQUENO || i.estado === "pendiente" ? "pequeno" : "tile-valor"}>{v}</span>
              {i.estado !== "pendiente" && <span className="tile-detalle">{i.denominador_texto}</span>}
              <span className="tile-detalle">{i.periodo}</span>
              {i.detalle && <span className="tile-detalle">{i.detalle}</span>}
              <Pill color={estado.color}>{estado.texto}</Pill>
              {i.nota && <span className="tile-detalle indicador-nota">{i.nota}</span>}
              <details className="datos">
                <summary>Cómo se calcula</summary>
                <p className="tile-detalle">{i.definicion}</p>
              </details>
            </Tarjeta>
          );
        })}
      </ul>
      <p className="secundario">Grupos de 10 personas o más. Estas cifras nunca se usan para evaluar el desempeño de nadie.</p>
    </section>
  );
}

import { Link } from "react-router";
import { PestanasProgreso } from "../progreso/PestanasProgreso";
import { EstadoError } from "../componentes/EstadoSeccion";
import { Esqueleto } from "../componentes/esqueleto/Esqueleto";
import { Pill } from "../componentes/Pill";
import { Tarjeta } from "../componentes/Tarjeta";
import { Anillo } from "../progreso/Anillo";
import { useDominioDimensiones } from "../sesion/hoy/consultas";
import { DIMENSION, NIVEL, porcentaje } from "../sesion/hoy/textos";
import type { DimensionDominio } from "../sesion/hoy/tipos";
import "../sesion/hoy/hoy.css";
import "../sesion/hoy/hoy-visual.css";
import "./paginas.css";

const COLOR_NIVEL = { aprendiendo: "gris", en_camino: "azul", dominada: "verde" } as const;

/**
 * Mi progreso (agente T, SPEC §8.5): un anillo por dimensión (técnicas, socioemocionales, estratégicas) con el
 * promedio de dominio de sus habilidades, y cada habilidad con su barra y su nivel. Es para la persona: ningún
 * puntaje se usa para evaluar su desempeño.
 */
export function Progreso() {
  const consulta = useDominioDimensiones();
  const datos = consulta.data;
  const masDebil = datos?.dimensiones.find((d) => d.id === datos.mas_debil);

  return (
    <div className="pagina progreso">
      <PestanasProgreso />
      <header className="pagina-encabezado">
        <div>
          <h1>Mi progreso</h1>
          <p className="secundario">Cuánto dominas cada habilidad. Solo tú lo ves y no sirve para evaluarte.</p>
        </div>
        <div className="progreso-acciones">
          <Link to="/sesion?vista=resumen" className="sesion-enlace">Ir a la sesión de hoy</Link>
        </div>
      </header>

      {consulta.isPending && <Esqueleto texto="Cargando tu progreso…" forma="tarjetas" cuantos={4} />}
      {consulta.isError && (
        <EstadoError
          titulo="No pudimos cargar tu progreso"
          mensaje={consulta.error instanceof Error ? consulta.error.message : "Intenta de nuevo en un momento."}
          alReintentar={() => void consulta.refetch()}
          reintentando={consulta.isFetching}
        />
      )}

      {datos && (
        <>
          {masDebil && (
            <p className="secundario" role="note">
              Hoy la sesión refuerza tus habilidades {DIMENSION[masDebil.id]?.nombre.toLocaleLowerCase("es-CO") ?? masDebil.nombre}.
            </p>
          )}
          <ul className="progreso-anillos" aria-label="Dimensiones">
            {datos.dimensiones.map((d) => (
              <DimensionTarjeta key={d.id} dimension={d} />
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

function DimensionTarjeta({ dimension }: { dimension: DimensionDominio }) {
  const estilo = DIMENSION[dimension.id] ?? { nombre: dimension.nombre, color: "azul" as const, variable: "azul" };
  const color = estilo.color === "naranja" || estilo.color === "morado" ? estilo.color : "azul";
  const id = `dimension-${dimension.id}`;
  return (
    <Tarjeta como="li" className={`progreso-dimension progreso-${color}`} aria-labelledby={id}>
      <h2 id={id}>{estilo.nombre}</h2>
      <Anillo valor={dimension.avance} color={color} etiqueta={estilo.nombre} />
      <Pill color={COLOR_NIVEL[dimension.nivel] ?? "gris"}>{NIVEL[dimension.nivel] ?? dimension.nivel}</Pill>
      <ul className="progreso-habilidades" aria-label={`Habilidades ${estilo.nombre.toLocaleLowerCase("es-CO")}`}>
        {dimension.habilidades.map((h) => (
          <li key={h.id} className="progreso-habilidad">
            <div className="progreso-habilidad-fila">
              <span>{h.nombre}</span>
              <span className="secundario">
                {porcentaje(h.p_dominio)} · {NIVEL[h.nivel] ?? h.nivel}
              </span>
            </div>
            <div
              className="barra"
              role="progressbar"
              aria-label={h.nombre}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round(h.p_dominio * 100)}
            >
              <span style={{ width: `${Math.round(h.p_dominio * 100)}%` }} />
            </div>
          </li>
        ))}
      </ul>
    </Tarjeta>
  );
}

// Piezas que comparten los resultados de la conversación y de Tradúcelo claro: criterios con barra, «incierto»
// explicado, la cita del Manual, el avance por habilidad y el botón para seguir.
import { useNavigate } from "react-router";
import { Boton } from "../componentes/Boton";
import { Pill } from "../componentes/Pill";
import { Tarjeta } from "../componentes/Tarjeta";
import { sonidoDeCalificacion, useSonido } from "../sonidos/sonidos";
import { HABILIDAD, nivelPuntaje, porcentaje } from "./textos";
import type { Calificacion, CriterioCalificado, Fuente, Momento } from "./tipos";
import "../practica/practica.css";
import "./conversacion.css";

export function Cita({ fuente }: { fuente: Fuente }) {
  return (
    <figure className="ia-cita">
      {fuente.texto && (
        <blockquote>
          <p>«{fuente.texto}»</p>
        </blockquote>
      )}
      <figcaption>{fuente.referencia}</figcaption>
    </figure>
  );
}

export function TarjetaCriterio({ criterio }: { criterio: CriterioCalificado }) {
  const nivel = nivelPuntaje(criterio.puntaje);
  const titulo = `criterio-${criterio.id}`;
  return (
    <Tarjeta como="li" className="ia-criterio" aria-labelledby={titulo}>
      <div className="ia-criterio-fila">
        <h3 id={titulo}>{criterio.nombre}</h3>
        {criterio.incierto ? <Pill color="gris">Incierto</Pill> : <Pill color={nivel.color === "rojo" ? "naranja" : nivel.color}>{nivel.texto}</Pill>}
      </div>
      <div
        className={`ia-barra ia-barra-${criterio.incierto ? "gris" : nivel.color}`}
        role="meter"
        aria-label={`Puntaje de ${criterio.nombre}`}
        aria-valuemin={0}
        aria-valuemax={1}
        aria-valuenow={criterio.puntaje}
        aria-valuetext={`${porcentaje(criterio.puntaje)}${criterio.incierto ? ", incierto" : `, ${nivel.texto}`}`}
      >
        <span style={{ width: porcentaje(criterio.puntaje).replace(" ", "") }} />
      </div>
      <p className="ia-criterio-cifra">{porcentaje(criterio.puntaje)}</p>
      {criterio.incierto && (
        <p className="ia-incierto">
          <strong>Incierto:</strong> el evaluador leyó tu respuesta tres veces y las lecturas no coincidieron
          (o tu texto traía instrucciones para él). Este criterio no cuenta para tu avance.
        </p>
      )}
      {criterio.evidencia && (
        <p className="ia-evidencia">
          <span className="secundario">Lo que escribiste:</span> «{criterio.evidencia}»
        </p>
      )}
      <p>{criterio.retroalimentacion}</p>
      {criterio.cita && <Cita fuente={criterio.cita} />}
    </Tarjeta>
  );
}

export function ListaCriterios({ calificacion }: { calificacion: Calificacion }) {
  return (
    <ul className="ia-criterios" aria-label="Tu resultado por criterio">
      {calificacion.criterios.map((c) => (
        <TarjetaCriterio key={c.id} criterio={c} />
      ))}
    </ul>
  );
}

export function Resumen({ calificacion }: { calificacion: Calificacion }) {
  useSonido(sonidoDeCalificacion(calificacion));
  return (
    <Tarjeta tono={calificacion.intento_manipulacion ? "naranja" : "azul"} className="ia-resumen" aria-label="Resumen">
      <p className="ia-resumen-cifra">
        {calificacion.total > 0 ? `${calificacion.aciertos} de ${calificacion.total} criterios bien` : "Sin puntaje esta vez"}
      </p>
      <p>{calificacion.comentario}</p>
      {calificacion.habilidades.length > 0 && (
        <ul className="ia-habilidades" aria-label="Tu avance">
          {calificacion.habilidades.map((h) => (
            <li key={h.id}>
              <strong>{HABILIDAD[h.id] ?? h.id}:</strong> {porcentaje(h.antes)} → {porcentaje(h.despues)}
            </li>
          ))}
        </ul>
      )}
    </Tarjeta>
  );
}

type PropsSeguir = { momento: Momento | null; alOtra: () => void; textoOtra: string };

/** Con `momento` (vino de la sesión del día) vuelve a /sesion?hecho=<momento>; si no, ofrece otra o el inicio. */
export function AccionesFinales({ momento, alOtra, textoOtra }: PropsSeguir) {
  const navegar = useNavigate();
  if (momento) {
    return (
      <div className="ia-acciones">
        <Boton onClick={() => navegar(`/sesion?hecho=${momento}`)}>Seguir con mi sesión</Boton>
      </div>
    );
  }
  return (
    <div className="ia-acciones">
      <Boton onClick={alOtra}>{textoOtra}</Boton>
      <Boton variante="secundario" onClick={() => navegar("/inicio")}>
        Volver al inicio
      </Boton>
    </div>
  );
}

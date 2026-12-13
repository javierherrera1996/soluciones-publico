import { Fragment } from "react";
import { clases } from "../componentes/clases";
import { Pill } from "../componentes/Pill";
import { NOMBRE_DIVISION, type Division, type LigaSemanal } from "../gamificacion/tipos";
import "./liga.css";

const ORDEN: Division[] = ["bronce", "plata", "oro", "diamante"];

export function PillDivision({ division }: { division: Division }) {
  return <Pill className={`division division-${division}`}>Liga {NOMBRE_DIVISION[division]}</Pill>;
}

/** «cierra en 2 días» / «cierra en 5 horas» / «cierra en minutos». */
export function textoCierre(cierra: string, ahora = new Date()): string {
  const ms = new Date(cierra).getTime() - ahora.getTime();
  if (ms <= 0) return "está cerrando";
  const horas = Math.floor(ms / 3_600_000);
  if (horas >= 48) return `cierra en ${Math.floor(horas / 24)} días`;
  if (horas >= 24) return "cierra mañana";
  if (horas >= 1) return `cierra en ${horas} ${horas === 1 ? "hora" : "horas"}`;
  return "cierra en minutos";
}

export function divisionVecina(division: Division, paso: 1 | -1): Division | null {
  return ORDEN[ORDEN.indexOf(division) + paso] ?? null;
}

/** La tabla del grupo: zonas de ascenso y descenso con flecha y texto (el color nunca va solo). */
export function TablaLiga({ liga }: { liga: LigaSemanal }) {
  const { jugadores, cupos } = liga;
  const primeraBaja = jugadores.findIndex((j) => j.zona === "baja");
  const ultimaSube = jugadores.reduce((ultima, j, i) => (j.zona === "sube" ? i : ultima), -1);
  return (
    <ol className="liga-tabla" aria-label="Tabla del grupo">
      {jugadores.map((j, i) => (
        <Fragment key={`${j.posicion}-${j.alias}`}>
          {i === primeraBaja && cupos.bajan > 0 && (
            <li className="liga-separador" aria-hidden="true">
              Desde aquí bajan
            </li>
          )}
          <li
            className={clases(
              "liga-fila",
              j.zona === "sube" && "liga-fila-sube",
              j.zona === "baja" && "liga-fila-baja",
              j.soy_yo && "liga-fila-yo",
            )}
            aria-current={j.soy_yo ? "true" : undefined}
          >
            <span className="liga-posicion">{j.posicion}</span>
            <span className="liga-nombre">
              <strong>{j.alias}</strong>
              {j.soy_yo && <Pill color="azul">Tú</Pill>}
              {j.sintetico && <Pill>jugador de ejemplo</Pill>}
            </span>
            <span className="liga-xp">
              {j.xp_semana} XP
              {j.zona === "sube" && <small className="liga-zona-sube">↑ Sube</small>}
              {j.zona === "baja" && <small className="liga-zona-baja">↓ Baja</small>}
            </span>
          </li>
          {i === ultimaSube && i < jugadores.length - 1 && (
            <li className="liga-separador" aria-hidden="true">
              Hasta aquí suben
            </li>
          )}
        </Fragment>
      ))}
    </ol>
  );
}

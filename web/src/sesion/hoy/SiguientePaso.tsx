import { QueryClientContext } from "@tanstack/react-query";
import { useContext } from "react";
import { Link } from "react-router";
import { Tarjeta } from "../../componentes/Tarjeta";
import { useGamificacion } from "../../gamificacion/consultas";
import { AnilloMeta } from "../../gamificacion/MetaDiaria";
import { Racha } from "../../gamificacion/Racha";
import { MOMENTO } from "./textos";
import type { Momento, MomentoSesion } from "./tipos";
import "./siguiente-paso.css";

/** Indicador Calentamiento → Reto → Bonus: marca los hechos y el actual (SPEC §15.5). El texto dice el estado. */
export function PasosSesion({ momentos, actual }: { momentos: readonly MomentoSesion[]; actual: Momento | null }) {
  return (
    <ol className="hoy-pasos" aria-label="Pasos de la sesión">
      {momentos.map((m) => {
        const hecho = m.estado === "hecho";
        const ahora = m.momento === actual;
        return (
          <li key={m.momento} className={hecho ? "hoy-paso-hecho" : ahora ? "hoy-paso-ahora" : undefined} aria-current={ahora ? "step" : undefined}>
            <span className="hoy-paso-marca" aria-hidden="true">
              {hecho ? (
                <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round">
                  <path d="m5 12 5 5 9-10" />
                </svg>
              ) : (
                MOMENTO[m.momento].numero
              )}
            </span>
            <span>{MOMENTO[m.momento].nombre}</span>
            <span className="g-solo-lector">{hecho ? ": hecho" : ahora ? ": ahora" : ": después"}</span>
          </li>
        );
      })}
    </ol>
  );
}

/** Columna derecha de Hoy en escritorio: racha, meta de hoy y nivel, con menos peso que la acción principal. */
export function ColumnaConstancia() {
  return useContext(QueryClientContext) ? <Constancia /> : null;
}

function Constancia() {
  const { data: estado } = useGamificacion();
  if (!estado) return null;
  const { racha, nivel, meta_diaria: meta } = estado;
  const faltan = Math.max(nivel.xp_hasta - estado.xp_total, 0);
  return (
    <Tarjeta className="hoy-constancia">
      <h2 className="hoy-subtitulo">Tu constancia</h2>
      <div className="hoy-constancia-fila">
        <Racha dias={racha.dias} practicoHoy={racha.practico_hoy} tamano="grande" />
        <p>
          <strong>Racha</strong>
          <span className="secundario">{racha.practico_hoy ? "Ya practicaste hoy." : "Practica hoy para no perderla."}</span>
        </p>
      </div>
      <div className="hoy-constancia-fila">
        <AnilloMeta meta={meta} lado={44} />
        <p>
          <strong>{meta.cumplida ? "Meta de hoy cumplida" : "Meta de hoy"}</strong>
          <span className="secundario">
            {meta.hechos} de {meta.total} momentos
          </span>
        </p>
      </div>
      <p className="hoy-constancia-nivel">
        <strong>Nivel {nivel.numero}</strong> · {estado.xp_total} XP
        <span className="secundario"> · faltan {faltan} XP para el nivel {nivel.numero + 1}</span>
      </p>
      <Link to="/liga" className="enlace">Ver la liga</Link>
    </Tarjeta>
  );
}

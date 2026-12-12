// Piezas que comparten los pasos del reto: foco al cambiar de paso, encabezado con avance, meta diaria y cifra de la racha.
import { useEffect, useId, useRef } from "react";
import { Tarjeta } from "../componentes/Tarjeta";
import { clases } from "../componentes/clases";
import type { EstadoJuego } from "../lib/tipos";
import { formatoNumero } from "./textos";

/** Devuelve un ref que recibe el foco al montarse (si `activo`). Se usa en el título de cada paso. */
export function useFocoAlMontar<T extends HTMLElement>(activo = true) {
  const ref = useRef<T>(null);
  useEffect(() => {
    if (activo) ref.current?.focus();
    // Solo al montarse: cada paso es un componente nuevo.
  }, []);
  return ref;
}

export const TOTAL_PASOS = 3;

type PropsEncabezado = {
  paso: 1 | 2 | 3;
  nombrePaso: string;
  titulo: string;
  alSalir?: () => void;
};

/** Encabezado de un paso del reto: «Reto del día · Paso 1 de 3», título con foco y barra de avance. */
export function EncabezadoPaso({ paso, nombrePaso, titulo, alSalir }: PropsEncabezado) {
  const tituloRef = useFocoAlMontar<HTMLHeadingElement>();
  return (
    <header className="paso-encabezado">
      <div className="paso-fila">
        <p className="paso-etiqueta">
          Reto del día · Paso {paso} de {TOTAL_PASOS}
        </p>
        {alSalir && (
          <button type="button" className="enlace" onClick={alSalir}>
            Salir del reto
          </button>
        )}
      </div>
      <h1 ref={tituloRef} tabIndex={-1} className="practica-foco">
        {titulo}
      </h1>
      <div
        className="practica-barra"
        role="progressbar"
        aria-label="Avance del reto"
        aria-valuemin={0}
        aria-valuemax={TOTAL_PASOS}
        aria-valuenow={paso}
        aria-valuetext={`Paso ${paso} de ${TOTAL_PASOS}: ${nombrePaso}`}
      >
        <span style={{ width: `${(paso / TOTAL_PASOS) * 100}%` }} />
      </div>
    </header>
  );
}

/** Tarjeta «Meta diaria»: barra con el XP de hoy contra la meta (EstadoJuego). */
export function TarjetaMeta({ juego }: { juego: EstadoJuego }) {
  const idTitulo = useId();
  const { xp_hoy: hoy, meta_diaria: meta } = juego;
  const cumplida = hoy >= meta;
  return (
    <Tarjeta className="meta" aria-labelledby={idTitulo}>
      <h2 id={idTitulo}>Meta diaria</h2>
      <div className="meta-fila">
        <div
          className="practica-barra"
          role="progressbar"
          aria-labelledby={idTitulo}
          aria-valuemin={0}
          aria-valuemax={meta}
          aria-valuenow={Math.min(hoy, meta)}
          aria-valuetext={`${formatoNumero(hoy)} de ${formatoNumero(meta)} XP`}
        >
          <span style={{ width: `${Math.min(100, (hoy / meta) * 100)}%` }} />
        </div>
        <span className="meta-cifra">
          {formatoNumero(hoy)} / {formatoNumero(meta)} XP
        </span>
      </div>
      <p className="secundario">
        {cumplida ? "¡Cumpliste la meta de hoy!" : `Te faltan ${formatoNumero(meta - hoy)} XP para la meta de hoy.`}
      </p>
    </Tarjeta>
  );
}

/**
 * Cifra grande de la racha. Si subió, la cifra vieja sale hacia arriba y la nueva entra con un salto (CSS);
 * con «reducir movimiento» solo se ve la nueva. La vieja es decorativa (aria-hidden).
 */
export function CifraRacha({ antes, nueva }: { antes: number; nueva: number }) {
  const sube = nueva > antes;
  return (
    <p className={clases("cifra-racha", sube && "cifra-racha--sube")}>
      {sube && (
        <span className="cifra-racha-antes" aria-hidden="true">
          {formatoNumero(antes)}
        </span>
      )}
      <span className="cifra-racha-nueva">{formatoNumero(nueva)}</span>
    </p>
  );
}

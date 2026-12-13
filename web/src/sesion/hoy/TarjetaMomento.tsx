import type { Ref } from "react";
import { Boton } from "../../componentes/Boton";
import { Pill } from "../../componentes/Pill";
import { Tarjeta } from "../../componentes/Tarjeta";
import { cantidadTexto, DIMENSION, MOMENTO, nombreJuego, porcentaje, TIPO } from "./textos";
import type { JuegoSesion, MomentoSesion } from "./tipos";
import "./hoy-visual.css";

export type Situacion = "hecho" | "ahora" | "despues";

type Props = {
  momento: MomentoSesion;
  situacion: Situacion;
  empezando: boolean;
  alEmpezar: () => void;
  tituloRef?: Ref<HTMLHeadingElement>;
  /** Debajo de «Tu siguiente paso»: menos peso visual y su botón es secundario (la acción principal está arriba). */
  compacta?: boolean;
};

const SITUACION: Record<Situacion, { texto: string; color: "verde" | "azul" | "gris" }> = {
  hecho: { texto: "✓ Hecho", color: "verde" },
  ahora: { texto: "Ahora", color: "azul" },
  despues: { texto: "Después", color: "gris" },
};

/** Un momento de la sesión: qué juego, qué habilidad y por qué, y el botón para empezarlo. */
export function TarjetaMomento({ momento, situacion, empezando, alEmpezar, tituloRef, compacta = false }: Props) {
  const m = MOMENTO[momento.momento];
  const dimension = DIMENSION[momento.dimension];
  const id = `momento-${momento.momento}`;
  return (
    <Tarjeta
      como="li"
      tono={situacion === "hecho" ? "verde" : situacion === "ahora" && !compacta ? "azul" : "neutro"}
      className={`momento momento-${situacion}${compacta ? " momento-compacta" : ""}`}
      aria-labelledby={id}
    >
      <div className="momento-arriba">
        <p className="momento-numero etiqueta">
          {m.numero} · {m.duracion}
        </p>
        <Pill color={SITUACION[situacion].color}>{SITUACION[situacion].texto}</Pill>
      </div>
      <h2 id={id} ref={tituloRef} tabIndex={-1}>
        {m.nombre}
      </h2>
      <p className="momento-juego">
        {nombreJuego(momento.juego)}
        <span className="secundario"> · {TIPO[momento.tipo] ?? momento.tipo} · {cantidadTexto(momento.juego as JuegoSesion, momento.cantidad)}</span>
      </p>
      <div className="momento-pills">
        <Pill color={dimension?.color ?? "gris"}>{dimension?.nombre ?? momento.dimension}</Pill>
        {momento.xp_doble && <Pill color="naranja">XP doble</Pill>}
        {momento.motivo === "repaso" && <Pill color="morado">Repaso</Pill>}
      </div>
      <p className="momento-habilidad">
        {momento.habilidad} <span className="secundario">· {porcentaje(momento.p_dominio)} de dominio</span>
      </p>
      {!compacta && <p className="secundario momento-motivo">
        {momento.motivo === "repaso"
          ? "Ya la dominaste: un repaso corto para que no se olvide."
          : `Es tu habilidad para reforzar en ${dimension?.nombre.toLocaleLowerCase("es-CO") ?? momento.dimension}.`}
      </p>}
      {situacion !== "hecho" && (
        <Boton
          variante={situacion === "ahora" && !compacta ? "principal" : "secundario"}
          className="momento-boton"
          onClick={alEmpezar}
          disabled={empezando}
          aria-label={`Empezar ${m.nombre.toLocaleLowerCase("es-CO")}`}
        >
          {empezando ? "Abriendo…" : "Empezar"}
        </Boton>
      )}
    </Tarjeta>
  );
}

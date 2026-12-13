import mujerAnimada from "./mujer-brazos-arriba.svg";
import mujerQuieta from "./mujer-brazos-arriba-quieta.svg";
import "./pausa.css";

type Props = { lado?: number; animada?: boolean };

/**
 * Ilustración propia (SVG, sin personas reales): una mujer de chaqueta roja que sube los brazos por encima de la cabeza.
 * Con `animada`, los brazos suben y bajan (ciclo de 3,2 s). Si el sistema pide menos movimiento, se muestra quieta.
 */
export function FiguraEstiramiento({ lado = 160, animada = false }: Props) {
  const alto = Math.round((lado * 509) / 540);
  const quieta = <img className="figura" src={mujerQuieta} width={lado} height={alto} alt="" aria-hidden="true" />;
  if (!animada) return quieta;
  return (
    <picture>
      <source srcSet={mujerQuieta} media="(prefers-reduced-motion: reduce)" />
      <img className="figura figura-animada" src={mujerAnimada} width={lado} height={alto} alt="" aria-hidden="true" />
    </picture>
  );
}

/** Un círculo que crece (inhala), se queda (sostén) y se encoge (exhala). Lo mueve la clase de la fase. */
export function CirculoRespiracion({ fase }: { fase: "inhala" | "sosten" | "exhala" | "quieto" }) {
  return (
    <div className={`respiracion-circulo respiracion-${fase}`} aria-hidden="true">
      <span />
    </div>
  );
}

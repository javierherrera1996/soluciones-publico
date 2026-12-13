import "./pausa.css";

type Props = { lado?: number; animada?: boolean };

/**
 * Ilustración propia (SVG, sin personas reales): una figura sentada que sube los brazos por encima de la cabeza.
 * Con `animada`, los brazos suben y bajan despacio (4 s arriba, 4 s abajo). Sin movimiento si el sistema lo pide.
 */
export function FiguraEstiramiento({ lado = 160, animada = false }: Props) {
  return (
    <svg
      className={animada ? "figura figura-animada" : "figura"}
      width={lado}
      height={lado}
      viewBox="0 0 120 140"
      aria-hidden="true"
    >
      {/* Silla */}
      <rect x="30" y="100" width="62" height="8" rx="4" fill="#afafaf" />
      <rect x="34" y="106" width="6" height="30" rx="3" fill="#afafaf" />
      <rect x="82" y="106" width="6" height="30" rx="3" fill="#afafaf" />
      <rect x="84" y="62" width="7" height="44" rx="3.5" fill="#afafaf" />
      {/* Piernas */}
      <path d="M48 100 L46 132 M72 100 L74 132" stroke="#0a6ea8" strokeWidth="11" strokeLinecap="round" />
      {/* Brazos (detrás del torso) */}
      <line className="figura-brazo figura-brazo-izq" x1="48" y1="56" x2="40" y2="96" stroke="#e8b48a" strokeWidth="9" strokeLinecap="round" />
      <line className="figura-brazo figura-brazo-der" x1="72" y1="56" x2="80" y2="96" stroke="#e8b48a" strokeWidth="9" strokeLinecap="round" />
      {/* Torso */}
      <path d="M44 52 Q60 46 76 52 L78 100 Q60 106 42 100 Z" fill="#58cc02" stroke="#46a302" strokeWidth="2.5" strokeLinejoin="round" />
      {/* Cabeza */}
      <circle cx="60" cy="32" r="14" fill="#e8b48a" />
      <path d="M46 30 Q48 16 60 16 Q73 16 74 30 Q66 24 58 25 Q51 26 46 30 Z" fill="#3c3c3c" />
      <path d="M55 37 Q60 41 65 37" stroke="#3c3c3c" strokeWidth="2" fill="none" strokeLinecap="round" />
    </svg>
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

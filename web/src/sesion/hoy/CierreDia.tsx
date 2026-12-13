import { useId } from "react";
import { Link } from "react-router";
import { useGamificacion } from "../../gamificacion/consultas";
import "./cierre.css";

/**
 * Hoy cuando la sesión del día ya está hecha (calentamiento, reto y bonus): un aviso compacto de «sesión completa» y
 * tres prácticas opcionales del mismo peso, con duración y qué vas a hacer. Ninguna compite como acción principal:
 * el día ya está hecho. Elegida por el Product Owner el 13-dic-2026 entre tres propuestas.
 */
/* ---------- Piezas comunes ---------- */

function Trazo({ d, tamano = 24 }: { d: string; tamano?: number }) {
  return (
    <svg viewBox="0 0 24 24" width={tamano} height={tamano} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={d} />
    </svg>
  );
}

const CHULO = "m5 12 5 5 9-10";
const FLECHA = "M5 12h14M13 6l6 6-6 6";
const ICONO_CHAT = "M4 5h16v11H9l-5 4zM8 9h8M8 12h5";
const ICONO_AUDIO = "M4 14v-2a8 8 0 0 1 16 0v2M4 14a2 2 0 0 1 2-2h1v7H6a2 2 0 0 1-2-2zM20 14a2 2 0 0 0-2-2h-1v7h1a2 2 0 0 0 2-2z";
const ICONO_CONFIANZA = "M12 21s-8-4.5-8-11a4.5 4.5 0 0 1 8-2.8A4.5 4.5 0 0 1 20 10c0 6.5-8 11-8 11z";

function XpDeHoy() {
  const { data } = useGamificacion();
  if (!data || data.xp_hoy <= 0) return null;
  return (
    <span className="cierre-xp">
      <strong>+{data.xp_hoy} XP</strong> hoy
    </span>
  );
}

/* ---------- Extras para elegir ---------- */

type Extra = { ruta: string; titulo: string; minutos: string; detalle: string; icono: string; tono: "azul" | "morado" | "naranja" };

const EXTRAS: readonly Extra[] = [
  {
    ruta: "/jugar/conversacion",
    titulo: "Caso con la IA",
    minutos: "3 min",
    detalle: "Atiende por chat a un ciudadano simulado y recibe comentarios al final.",
    icono: ICONO_CHAT,
    tono: "azul",
  },
  {
    ruta: "/jugar/escucha",
    titulo: "Escucha y decide",
    minutos: "2 min",
    detalle: "Oye tres escenas con audio y elige cómo seguir en cada una.",
    icono: ICONO_AUDIO,
    tono: "morado",
  },
  {
    ruta: "/confianza",
    titulo: "Juego de confianza",
    minutos: "3 min",
    detalle: "Decisiones cortas con otras personas del servicio. Es para el estudio, no da XP.",
    icono: ICONO_CONFIANZA,
    tono: "naranja",
  },
];

export function CierreDia() {
  const idTitulo = useId();
  return (
    <>
      <div className="cierre-aviso" role="status">
        <span className="cierre-sello cierre-sello-chico" aria-hidden="true"><Trazo d={CHULO} tamano={20} /></span>
        <p>
          <strong>Sesión de hoy completa.</strong> Hiciste el calentamiento, el reto y el bonus. <XpDeHoy />
        </p>
      </div>
      <section className="cierre-extras" aria-labelledby={idTitulo}>
        <h2 id={idTitulo} className="cierre-extras-titulo">¿Te quedan unos minutos? Elige un extra</h2>
        <p className="secundario">Todo esto es opcional. Mañana te espera una sesión nueva.</p>
        <ul className="cierre-extras-lista">
          {EXTRAS.map((e) => (
            <li key={e.ruta}>
              <Link to={e.ruta} className={`cierre-extra cierre-extra-${e.tono}`}>
                <span className="cierre-extra-icono" aria-hidden="true"><Trazo d={e.icono} tamano={26} /></span>
                <span className="cierre-extra-cuerpo">
                  <span className="cierre-extra-fila">
                    <strong>{e.titulo}</strong>
                    <span className="cierre-extra-tiempo">{e.minutos}</span>
                  </span>
                  <span className="cierre-extra-detalle">{e.detalle}</span>
                </span>
                <span className="cierre-extra-flecha" aria-hidden="true"><Trazo d={FLECHA} tamano={20} /></span>
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}

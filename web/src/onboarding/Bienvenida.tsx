import { useEffect, useId, useRef, useState, type KeyboardEvent, type ReactNode, type RefObject } from "react";
import { Boton } from "../componentes/Boton";
import type { Perfil } from "../lib/tipos";
import { CANALES, ENTIDADES, guardarBienvenida, leerBienvenida, type Canal } from "./almacen";
import "./onboarding.css";

const TOTAL = 4;
const ENFOCABLES = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea, [tabindex]:not([tabindex="-1"])';

/**
 * Bienvenida de la primera vez (solo usuarios): 4 pasos cortos en un diálogo de vidrio, con indicador de pasos,
 * «Siguiente» y «Saltar». Foco atrapado dentro del diálogo; Esc equivale a «Saltar».
 */
export function Bienvenida({ perfil }: { perfil: Perfil }) {
  const previo = leerBienvenida(perfil.id);
  const [paso, setPaso] = useState(1);
  const [entidad, setEntidad] = useState<string>(
    previo.entidad ?? (ENTIDADES.find((e) => e === perfil.entidad) as string | undefined) ?? "",
  );
  const [canal, setCanal] = useState<Canal | "">(previo.canal ?? "");
  const [autoriza, setAutoriza] = useState(false);
  const dialogo = useRef<HTMLDivElement>(null);
  const titulo = useRef<HTMLHeadingElement>(null);
  const ids = useId();

  // Al abrir y en cada paso, el foco va al título del paso (el lector de pantalla lo anuncia).
  useEffect(() => {
    titulo.current?.focus();
  }, [paso]);

  function saltar() {
    // La autorización queda pendiente: se puede dar después desde Perfil.
    guardarBienvenida(perfil.id, { visto: true });
  }

  function empezar() {
    guardarBienvenida(perfil.id, {
      visto: true,
      entidad: entidad || null,
      canal: canal || null,
      ...(autoriza ? { autorizado_en: new Date().toISOString() } : {}),
    });
  }

  function teclas(e: KeyboardEvent<HTMLDivElement>) {
    if (e.key === "Escape") {
      e.preventDefault();
      saltar();
      return;
    }
    if (e.key !== "Tab" || !dialogo.current) return;
    const enfocables = Array.from(dialogo.current.querySelectorAll<HTMLElement>(ENFOCABLES));
    if (enfocables.length === 0) return;
    const primero = enfocables[0];
    const ultimo = enfocables[enfocables.length - 1];
    const activo = document.activeElement;
    const dentro = enfocables.includes(activo as HTMLElement);
    if (e.shiftKey && (activo === primero || !dentro)) {
      e.preventDefault();
      ultimo.focus();
    } else if (!e.shiftKey && (activo === ultimo || !dentro)) {
      e.preventDefault();
      (dentro ? primero : enfocables[0]).focus();
    }
  }

  const tituloId = `${ids}-titulo`;
  const ultimoPaso = paso === TOTAL;

  return (
    <div className="bienvenida-fondo">
      <div
        ref={dialogo}
        className="bienvenida"
        role="dialog"
        aria-modal="true"
        aria-labelledby={tituloId}
        aria-describedby={`${ids}-paso`}
        onKeyDown={teclas}
      >
        <div className="bienvenida-cabecera">
          <p id={`${ids}-paso`} className="bienvenida-paso-texto">
            Paso {paso} de {TOTAL}
          </p>
          <ol className="bienvenida-puntos" aria-hidden="true">
            {Array.from({ length: TOTAL }, (_, i) => (
              <li key={i} className={i + 1 === paso ? "actual" : i + 1 < paso ? "hecho" : undefined} />
            ))}
          </ol>
        </div>

        {paso === 1 && (
          <Paso icono={<IconoHola />} titulo="Te damos la bienvenida a Cuidadores Play" tituloId={tituloId} refTitulo={titulo}>
            <p>Una práctica corta cada día para atender mejor a la ciudadanía.</p>
            <p className="secundario">
              Los juegos se basan en el Manual de Servicio a la Ciudadanía. <strong>No sirve para evaluar a nadie</strong>: tus
              resultados son para ti y para que practiques sin riesgo.
            </p>
          </Paso>
        )}

        {paso === 2 && (
          <Paso icono={<IconoReloj />} titulo="Cómo funciona" tituloId={tituloId} refTitulo={titulo}>
            <ul className="bienvenida-lista">
              <li>
                <strong>5 minutos al día.</strong> Una sesión corta, cuando puedas.
              </li>
              <li>
                <strong>3 momentos:</strong> calentamiento, reto y un bonus opcional con XP doble.
              </li>
              <li>
                <strong>XP, racha e insignias.</strong> Ganas XP en cada juego, cuidas tu racha de días y desbloqueas insignias.
              </li>
            </ul>
          </Paso>
        )}

        {paso === 3 && (
          <Paso icono={<IconoEntidad />} titulo="Tu entidad y canal de atención" tituloId={tituloId} refTitulo={titulo}>
            <p className="secundario">Nos ayuda a escoger casos parecidos a los que atiendes. Es opcional.</p>
            <label className="bienvenida-campo">
              <span>Entidad</span>
              <select value={entidad} onChange={(e) => setEntidad(e.target.value)}>
                <option value="">Prefiero no decir</option>
                {ENTIDADES.map((e) => (
                  <option key={e} value={e}>
                    {e}
                  </option>
                ))}
              </select>
            </label>
            <label className="bienvenida-campo">
              <span>Canal de atención</span>
              <select value={canal} onChange={(e) => setCanal(e.target.value as Canal | "")}>
                <option value="">Prefiero no decir</option>
                {CANALES.map((c) => (
                  <option key={c.valor} value={c.valor}>
                    {c.etiqueta}
                  </option>
                ))}
              </select>
            </label>
          </Paso>
        )}

        {paso === 4 && (
          <Paso icono={<IconoCandado />} titulo="Tus datos" tituloId={tituloId} refTitulo={titulo}>
            <p className="secundario">
              Guardamos tu nombre, correo, entidad y respuestas para armar tu práctica y mostrar resultados agregados de 10
              personas o más. Nada de esto se usa para evaluar tu desempeño. Puedes consultar, corregir o pedir que se
              borren tus datos (Ley 1581 de 2012).
            </p>
            <label className="bienvenida-check">
              <input type="checkbox" checked={autoriza} onChange={(e) => setAutoriza(e.target.checked)} />
              <span>Autorizo el tratamiento de mis datos personales para estos fines.</span>
            </label>
            {!autoriza && <p className="bienvenida-nota">Si no autorizas ahora, puedes hacerlo después desde Perfil.</p>}
          </Paso>
        )}

        <div className="bienvenida-acciones">
          <button type="button" className="bienvenida-saltar" onClick={saltar}>
            Saltar
          </button>
          {ultimoPaso ? (
            <Boton onClick={empezar}>Empezar</Boton>
          ) : (
            <Boton onClick={() => setPaso((p) => p + 1)}>Siguiente</Boton>
          )}
        </div>
      </div>
    </div>
  );
}

type PropsPaso = {
  icono: ReactNode;
  titulo: string;
  tituloId: string;
  refTitulo: RefObject<HTMLHeadingElement | null>;
  children: ReactNode;
};

function Paso({ icono, titulo, tituloId, refTitulo, children }: PropsPaso) {
  return (
    <section className="bienvenida-cuerpo">
      <span className="bienvenida-icono" aria-hidden="true">
        {icono}
      </span>
      <h2 id={tituloId} ref={refTitulo} tabIndex={-1}>
        {titulo}
      </h2>
      {children}
    </section>
  );
}

const svg = { width: 28, height: 28, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round" } as const;

function IconoHola() {
  return (
    <svg {...svg}>
      <path d="M12 21s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 11c0 5.6-7 10-7 10z" />
    </svg>
  );
}
function IconoReloj() {
  return (
    <svg {...svg}>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3 2" />
    </svg>
  );
}
function IconoEntidad() {
  return (
    <svg {...svg}>
      <path d="M3 21h18M5 21V10M19 21V10M9 21v-6h6v6M2 10l10-6 10 6" />
    </svg>
  );
}
function IconoCandado() {
  return (
    <svg {...svg}>
      <rect x="5" y="11" width="14" height="10" rx="2" />
      <path d="M8 11V7a4 4 0 0 1 8 0v4" />
    </svg>
  );
}

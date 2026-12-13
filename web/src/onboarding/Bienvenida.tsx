import { useEffect, useId, useRef, useState, type KeyboardEvent, type ReactNode, type RefObject } from "react";
import { Boton } from "../componentes/Boton";
import type { Perfil } from "../lib/tipos";
import { CANALES, leerBienvenida, posponerBienvenida, terminarIntro, type Canal } from "./almacen";
import { problemaNombre, useGuardarRegistro, type Registro } from "./registro";
import "./onboarding.css";

const TOTAL = 3;
const ENFOCABLES = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea, summary, [tabindex]:not([tabindex="-1"])';

/**
 * Bienvenida de la primera vez (solo usuarios): 3 pasos cortos en un diálogo de vidrio. Los dos primeros presentan
 * la app («Saltar» lleva directo al registro); el tercero, «Tu registro», guarda nombre, entidad, canal y la
 * autorización de datos con PUT /v1/yo/registro. «Empezar» exige la casilla; «Ahora no» deja el registro pendiente
 * y la bienvenida lo vuelve a pedir la próxima vez. Foco atrapado dentro del diálogo; Esc equivale a «Ahora no».
 */
export function Bienvenida({ perfil, registro }: { perfil: Perfil; registro: Registro }) {
  const previo = leerBienvenida(perfil.id);
  const [paso, setPaso] = useState(previo.visto && !previo.forzada ? TOTAL : 1);
  const [nombre, setNombre] = useState(registro.nombre ?? perfil.nombre ?? "");
  const [entidad, setEntidad] = useState<string>(
    registro.entidad && registro.entidades.includes(registro.entidad) ? registro.entidad : "",
  );
  const [canal, setCanal] = useState<Canal | "">(registro.canal ?? "");
  const [autoriza, setAutoriza] = useState(false);
  const [intento, setIntento] = useState(false);
  const guardar = useGuardarRegistro();
  const dialogo = useRef<HTMLDivElement>(null);
  const titulo = useRef<HTMLHeadingElement>(null);
  const ids = useId();

  // Al abrir y en cada paso, el foco va al título del paso (el lector de pantalla lo anuncia).
  useEffect(() => {
    titulo.current?.focus();
  }, [paso]);

  const problema = problemaNombre(nombre);

  function ahoraNo() {
    // El registro queda pendiente: la bienvenida vuelve la próxima vez, y se puede completar desde Perfil.
    posponerBienvenida(perfil.id);
  }

  function empezar() {
    setIntento(true);
    if (!autoriza || problema) return;
    guardar.mutate(
      { nombre: nombre.trim(), entidad: entidad || null, canal: canal || null, autoriza: true, version_texto: registro.texto.version },
      { onSuccess: () => terminarIntro(perfil.id) },
    );
  }

  function teclas(e: KeyboardEvent<HTMLDivElement>) {
    if (e.key === "Escape") {
      e.preventDefault();
      ahoraNo();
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
        aria-label="Te damos la bienvenida a Cuidadores Play"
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
          <Paso icono={<IconoCandado />} titulo="Tu registro" tituloId={tituloId} refTitulo={titulo}>
            <p className="secundario">Confirma tus datos. La entidad y el canal nos ayudan a escoger casos parecidos a los que atiendes.</p>
            <label className="bienvenida-campo">
              <span>Tu nombre</span>
              <input
                value={nombre}
                onChange={(e) => setNombre(e.target.value)}
                maxLength={80}
                autoComplete="name"
                aria-invalid={intento && problema ? true : undefined}
                aria-describedby={intento && problema ? `${ids}-nombre` : undefined}
              />
            </label>
            {intento && problema && (
              <p id={`${ids}-nombre`} className="bienvenida-error" role="alert">
                {problema}
              </p>
            )}
            <div className="bienvenida-dos">
              <label className="bienvenida-campo">
                <span>Entidad</span>
                <select value={entidad} onChange={(e) => setEntidad(e.target.value)}>
                  <option value="">Prefiero no decir</option>
                  {registro.entidades.map((e) => (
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
            </div>
            <div className="bienvenida-autorizacion">
              <p className="secundario">{registro.texto.resumen}</p>
              <details className="bienvenida-texto">
                <summary>Ver texto completo</summary>
                <p>{registro.texto.completo}</p>
              </details>
            </div>
            <label className="bienvenida-check">
              <input type="checkbox" checked={autoriza} onChange={(e) => setAutoriza(e.target.checked)} />
              <span>Autorizo el tratamiento de mis datos personales para estos fines (Ley 1581 de 2012).</span>
            </label>
            {intento && !autoriza ? (
              <p className="bienvenida-error" role="alert">
                Para completar tu registro marca la casilla. Si prefieres, elige «Ahora no».
              </p>
            ) : (
              !autoriza && <p className="bienvenida-nota">Sin la autorización tu registro queda pendiente.</p>
            )}
            {guardar.isError && (
              <p className="bienvenida-error" role="alert">
                {guardar.error.message || "No pudimos guardar tu registro. Intenta de nuevo."}
              </p>
            )}
          </Paso>
        )}

        <div className="bienvenida-acciones">
          {ultimoPaso ? (
            <>
              <button type="button" className="bienvenida-saltar" onClick={ahoraNo}>
                Ahora no
              </button>
              <Boton onClick={empezar} aria-disabled={!autoriza || guardar.isPending} disabled={guardar.isPending}>
                {guardar.isPending ? "Guardando…" : "Empezar"}
              </Boton>
            </>
          ) : (
            <>
              <button type="button" className="bienvenida-saltar" onClick={() => setPaso(TOTAL)}>
                Saltar
              </button>
              <Boton onClick={() => setPaso((p) => p + 1)}>Siguiente</Boton>
            </>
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
function IconoCandado() {
  return (
    <svg {...svg}>
      <rect x="5" y="11" width="14" height="10" rx="2" />
      <path d="M8 11V7a4 4 0 0 1 8 0v4" />
    </svg>
  );
}

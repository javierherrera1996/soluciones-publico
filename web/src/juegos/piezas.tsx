// Piezas que comparten los juegos rápidos: encabezado, «Caso ficticio», cita del Manual, avance por habilidad,
// estados de carga y error, y las acciones del final.
import type { ReactNode } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { Boton } from "../componentes/Boton";
import { EstadoCargando, EstadoError } from "../componentes/EstadoSeccion";
import { Pill } from "../componentes/Pill";
import { Tarjeta } from "../componentes/Tarjeta";
import { MENSAJE_INESPERADO } from "../lib/api";
import { useFocoAlMontar } from "../practica/piezas";
import { reproducir } from "../sonidos/sonidos";
import { esNoEncontrado } from "./consultas";
import { citaManual, leerHabilidad, leerMomento, nombreHabilidad, rutaSesionHecha } from "./logica";
import type { AvanceHabilidad, Fuente, Momento } from "./tipos";
import "./juegos.css";

/** `?habilidad=<id>&momento=<calentamiento|reto|bonus>` de la URL (los valores desconocidos se ignoran). */
export function useParametrosJuego(): { habilidad: string | null; momento: Momento | null } {
  const [params] = useSearchParams();
  return { habilidad: leerHabilidad(params.get("habilidad")), momento: leerMomento(params.get("momento")) };
}

/** Vibra si el teléfono lo permite: corto al acertar, doble al fallar. También suena (sonidos/). */
export function vibrar(acierto: boolean): void {
  reproducir(acierto ? "acierto" : "error");
  if (typeof navigator === "undefined" || typeof navigator.vibrate !== "function") return;
  try {
    navigator.vibrate(acierto ? 40 : [60, 80, 60]);
  } catch {
    // Algunos navegadores lo bloquean sin gesto de la persona: no pasa nada.
  }
}

/** A dónde vuelve «Salir»: a la sesión si el juego se abrió desde ella, si no a /jugar. */
function rutaSalida(momento: Momento | null): string {
  return momento ? "/sesion?vista=resumen" : "/jugar";
}

type PropsEncabezado = {
  /** «Juego rápido» o «Decidir». */
  tipo: string;
  juego: string;
  titulo: string;
  momento: Momento | null;
  ficticio?: boolean;
  children?: ReactNode;
};

/** «Juego rápido · ¿Qué le faltó?», título con foco al montarse, «Caso ficticio» y «Salir». */
export function EncabezadoJuego({ tipo, juego, titulo, momento, ficticio = false, children }: PropsEncabezado) {
  const tituloRef = useFocoAlMontar<HTMLHeadingElement>();
  const navegar = useNavigate();
  return (
    <header className="juego-encabezado">
      <div className="juego-encabezado-fila">
        <p className="juego-etiqueta">{juego === titulo ? tipo : `${tipo} · ${juego}`}</p>
        <button type="button" className="enlace" onClick={() => navegar(rutaSalida(momento))}>
          Salir
        </button>
      </div>
      <h1 ref={tituloRef} tabIndex={-1} className="juego-foco">
        {titulo}
      </h1>
      {ficticio && (
        <div className="juego-pills">
          <Pill color="morado">Caso ficticio</Pill>
        </div>
      )}
      {children}
    </header>
  );
}

/** «Lo dice el Manual, p. 12, cap. II» con la cita literal entre comillas. Nada si no hay fuentes. */
export function CitaDelManual({ fuentes }: { fuentes: ReadonlyArray<Fuente | null | undefined> }) {
  const cita = citaManual(fuentes);
  if (!cita) return null;
  return (
    <figure className="cita-manual">
      <figcaption>
        <span aria-hidden="true">📘 </span>
        {cita.etiqueta}
      </figcaption>
      {cita.cita && <blockquote>{/^[«“"]/.test(cita.cita) ? cita.cita : `«${cita.cita}»`}</blockquote>}
    </figure>
  );
}

function porcentaje(p: number): string {
  return `${Math.round(p * 100)} %`;
}

/** Avance por habilidad del resultado: aciertos de cada una y, si llega, el dominio antes y después. */
export function AvanceHabilidades({ habilidades }: { habilidades: readonly AvanceHabilidad[] }) {
  if (habilidades.length === 0) return null;
  return (
    <Tarjeta aria-labelledby="avance-habilidades-titulo">
      <h2 id="avance-habilidades-titulo">Tu avance por habilidad</h2>
      <ul className="avance-lista">
        {habilidades.map((h) => {
          const antes = h.p_dominio_antes;
          const despues = h.p_dominio_despues;
          const conDominio = typeof antes === "number" && typeof despues === "number";
          const valor = conDominio ? despues : h.total > 0 ? h.aciertos / h.total : 0;
          return (
            <li key={h.id} className="avance-item">
              <div className="avance-fila">
                <strong>{nombreHabilidad(h.id)}</strong>
                <span className="secundario">
                  {h.aciertos} de {h.total}
                </span>
              </div>
              <div
                className="juego-barra"
                role="progressbar"
                aria-label={conDominio ? `Dominio de ${nombreHabilidad(h.id)}` : `Aciertos en ${nombreHabilidad(h.id)}`}
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={Math.round(valor * 100)}
              >
                <span style={{ width: `${Math.round(valor * 100)}%` }} />
              </div>
              {conDominio && (
                <p className="secundario etiqueta">
                  Dominio: {porcentaje(antes)} → {porcentaje(despues)}
                  {despues > antes ? " ▲" : despues < antes ? " ▼" : ""}
                </p>
              )}
            </li>
          );
        })}
      </ul>
    </Tarjeta>
  );
}

/** Si el resultado dice `repetido: true`. */
export function AvisoRepetido() {
  return (
    <Tarjeta tono="azul" role="status">
      <p>
        <span aria-hidden="true">🔁 </span>
        Ya jugaste este caso esta semana: esta vez no suma de nuevo a tu avance.
      </p>
    </Tarjeta>
  );
}

type PropsCarga = {
  consulta: { isPending: boolean; isError: boolean; error: unknown; isFetching: boolean; refetch: () => unknown };
  textoCargando: string;
  momento: Momento | null;
};

/** Carga, «no hay casos por hoy» (NO_ENCONTRADO) o error con reintento. null si ya hay datos. */
export function EstadoCargaJuego({ consulta, textoCargando, momento }: PropsCarga) {
  if (consulta.isPending) return <EstadoCargando texto={textoCargando} />;
  if (!consulta.isError) return null;
  if (esNoEncontrado(consulta.error)) {
    return <SinCasos mensaje={consulta.error.message} momento={momento} />;
  }
  return (
    <EstadoError
      titulo="No pudimos cargar el juego"
      mensaje={consulta.error instanceof Error ? consulta.error.message : MENSAJE_INESPERADO}
      alReintentar={() => void consulta.refetch()}
      reintentando={consulta.isFetching}
    />
  );
}

/** NO_ENCONTRADO: el mensaje de la API y un botón para volver. */
export function SinCasos({ mensaje, momento }: { mensaje: string; momento: Momento | null }) {
  const navegar = useNavigate();
  return (
    <div className="juego-pantalla">
      <Tarjeta tono="naranja" role="status">
        <h2>
          <span aria-hidden="true">🌙 </span>Por hoy no hay más
        </h2>
        <p>{mensaje}</p>
      </Tarjeta>
      <div className="juego-pie">
        <Boton onClick={() => navegar(rutaSalida(momento))}>{momento ? "Volver a la sesión" : "Volver a jugar"}</Boton>
      </div>
    </div>
  );
}

type PropsAcciones = { momento: Momento | null; alJugarOtraVez: () => void };

/**
 * Acciones del final. Desde la sesión del día: «Continuar» vuelve a /sesion?hecho=<momento>.
 * Si no: «Jugar otra vez» (otro caso del mismo juego) y «Volver a jugar» (/jugar).
 */
export function AccionesFinales({ momento, alJugarOtraVez }: PropsAcciones) {
  const navegar = useNavigate();
  if (momento) {
    return (
      <div className="juego-pie">
        <Boton onClick={() => navegar(rutaSesionHecha(momento))}>Continuar</Boton>
      </div>
    );
  }
  // Al final no queda fija abajo: así no tapa el resultado.
  return (
    <div className="juego-acciones">
      <Boton onClick={alJugarOtraVez}>Jugar otra vez</Boton>
      <Boton variante="secundario" onClick={() => navegar("/jugar")}>
        Volver a jugar
      </Boton>
    </div>
  );
}

/** Burbuja de chat: el ciudadano a la izquierda (con su cara) o tú a la derecha. */
export function Burbuja({
  de,
  cara,
  etiqueta,
  children,
}: {
  de: "ciudadano" | "yo";
  cara?: string;
  etiqueta?: string;
  children: ReactNode;
}) {
  return (
    <div className={`charla-fila charla-fila-${de}`}>
      {de === "ciudadano" && cara && (
        <span className="charla-cara" aria-hidden="true">
          {cara}
        </span>
      )}
      <div className={`charla charla-${de}`}>
        <span className="sr-solo">{etiqueta ?? (de === "ciudadano" ? "Ciudadano:" : "Tú:")} </span>
        {children}
      </div>
    </div>
  );
}

const CANALES: Record<string, { icono: string; texto: string }> = {
  ventanilla: { icono: "🏢", texto: "Ventanilla" },
  telefono: { icono: "📞", texto: "Teléfono" },
  digital: { icono: "💬", texto: "Canal digital" },
};

/** Canal del caso: ventanilla, teléfono o digital. */
export function CanalCaso({ canal }: { canal: string }) {
  const c = CANALES[canal] ?? { icono: "📍", texto: canal };
  return (
    <p className="canal">
      <span aria-hidden="true">{c.icono}</span> {c.texto}
    </p>
  );
}

/** Error al enviar la respuesta: el mensaje de la API, sin perder lo que la persona ya marcó. */
export function AvisoEnvio({ error }: { error: unknown }) {
  if (!error) return null;
  return (
    <Tarjeta tono="rojo" role="alert">
      <p>{error instanceof Error ? error.message : MENSAJE_INESPERADO}</p>
    </Tarjeta>
  );
}

/** Marca con texto y símbolo (el color nunca va solo). */
export function Marca({ acierto, children }: { acierto: boolean; children: ReactNode }) {
  return (
    <span className={`marca-resultado ${acierto ? "marca-bien" : "marca-mal"}`}>
      <span aria-hidden="true">{acierto ? "✓" : "✗"}</span> {children}
    </span>
  );
}

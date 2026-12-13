import { useState } from "react";
import { Boton } from "../componentes/Boton";
import { Pill } from "../componentes/Pill";
import { fechaCorta, GRUPOS, letra, TIPOS_FUENTE, urlImagen } from "./formato";
import type { Fuente, Imagen, PreguntaAdmin } from "./tipos";

export type Decision = "aprobada" | "descartada";

type Props = {
  pregunta: PreguntaAdmin;
  esDemo: boolean;
  /** id del texto que explica por qué la cuenta demo no puede cambiar nada. */
  idNotaDemo: string;
  /** Lo que se está guardando de esta pregunta, o null. */
  guardando: Decision | null;
  /** Hay un cambio en curso (de esta u otra pregunta): las acciones esperan. */
  ocupado: boolean;
  /** Error del último intento sobre esta pregunta, ya en palabras. */
  error: string | null;
  alDecidir: (estado: Decision) => void;
  alEditar: (boton: HTMLButtonElement) => void;
};

/** Opciones con la correcta marcada, explicación, fuentes y las acciones del admin. */
export function DetallePregunta({ pregunta, esDemo, idNotaDemo, guardando, ocupado, error, alDecidir, alEditar }: Props) {
  const { id, opciones, correcta, explicacion, fuentes, estado, cita_verificada } = pregunta;
  const idSinCita = `preguntas-sin-cita-${id}`;
  const bloqueada = esDemo || ocupado;
  const descripcion = (...ids: Array<string | false>) => ids.filter(Boolean).join(" ") || undefined;

  return (
    <div className="preguntas-detalle">
      {pregunta.imagen && <ImagenPregunta key={pregunta.imagen.url} imagen={pregunta.imagen} />}

      <section className="preguntas-detalle-bloque" aria-labelledby={`${id}-opciones`}>
        <h3 id={`${id}-opciones`}>Opciones</h3>
        <ol className="preguntas-opciones">
          {opciones.map((opcion, i) => {
            const esCorrecta = i === correcta;
            return (
              <li key={i} className={esCorrecta ? "preguntas-opcion preguntas-opcion-correcta" : "preguntas-opcion"}>
                <span className="preguntas-letra" aria-hidden="true">
                  {letra(i)}
                </span>
                <span className="preguntas-opcion-texto">
                  <span className="solo-lector">Opción {letra(i)}: </span>
                  {opcion}
                </span>
                {esCorrecta && <Pill color="verde">Correcta</Pill>}
              </li>
            );
          })}
        </ol>
      </section>

      <section className="preguntas-detalle-bloque" aria-labelledby={`${id}-explicacion`}>
        <h3 id={`${id}-explicacion`}>Explicación</h3>
        <p>{explicacion}</p>
      </section>

      <section className="preguntas-detalle-bloque" aria-labelledby={`${id}-fuentes`}>
        <h3 id={`${id}-fuentes`}>{fuentes.length === 1 ? "Fuente" : "Fuentes"}</h3>
        <ul className="preguntas-fuentes">
          {fuentes.map((fuente, i) => (
            <FuenteLeible key={i} fuente={fuente} />
          ))}
        </ul>
        {!cita_verificada && (
          <p id={idSinCita} className="preguntas-aviso-sin-cita">
            <strong>Sin cita.</strong> La cita de un documento no aparece tal cual en él. Edita la fuente para corregirla:
            mientras tanto, la pregunta no se puede aprobar.
          </p>
        )}
      </section>

      <p className="preguntas-datos secundario">
        Grupo {GRUPOS[pregunta.grupo].toLocaleLowerCase("es-CO")} · Creada el {fechaCorta(pregunta.creada)} · Último cambio el{" "}
        {fechaCorta(pregunta.actualizada)} · <span className="preguntas-id">{id}</span>
      </p>

      <div className="preguntas-acciones">
        {estado !== "aprobada" && (
          <Boton
            onClick={() => alDecidir("aprobada")}
            disabled={bloqueada || !cita_verificada}
            aria-busy={guardando === "aprobada"}
            aria-describedby={descripcion(esDemo && idNotaDemo, !cita_verificada && idSinCita)}
          >
            {guardando === "aprobada" ? "Aprobando…" : "Aprobar"}
          </Boton>
        )}
        {estado !== "descartada" && (
          <Boton
            variante="secundario"
            onClick={() => alDecidir("descartada")}
            disabled={bloqueada}
            aria-busy={guardando === "descartada"}
            aria-describedby={descripcion(esDemo && idNotaDemo)}
          >
            {guardando === "descartada" ? "Descartando…" : "Descartar"}
          </Boton>
        )}
        <Boton
          variante="secundario"
          onClick={(evento) => alEditar(evento.currentTarget)}
          disabled={bloqueada}
          aria-haspopup="dialog"
          aria-describedby={descripcion(esDemo && idNotaDemo)}
        >
          Editar
        </Boton>
      </div>
      {esDemo && <p className="preguntas-nota-acciones secundario">Con la cuenta demo, las acciones están apagadas.</p>}
      {error && (
        <p className="preguntas-error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}

/** La imagen con su texto alternativo y, debajo, el crédito. Para revisarla, el admin también ve el alt. */
function ImagenPregunta({ imagen }: { imagen: Imagen }) {
  const [rota, setRota] = useState(false);
  return (
    <figure className="preguntas-figura">
      {rota ? (
        <p className="preguntas-figura-rota" role="note">
          No pudimos cargar la imagen <span className="preguntas-id">{imagen.url}</span>.
        </p>
      ) : (
        <img src={urlImagen(imagen.url)} alt={imagen.alt} loading="lazy" onError={() => setRota(true)} />
      )}
      <figcaption>
        {imagen.credito && <span className="preguntas-figura-credito">{imagen.credito}</span>}
        <span className="preguntas-figura-alt" aria-hidden={!rota}>
          Texto alternativo: {imagen.alt}
        </span>
      </figcaption>
    </figure>
  );
}

function FuenteLeible({ fuente }: { fuente: Fuente }) {
  const pagina = fuente.pagina ? `página ${fuente.pagina}` : null;
  return (
    <li className="preguntas-fuente">
      <span className="preguntas-fuente-tipo">{TIPOS_FUENTE[fuente.tipo]}</span>
      <p className="preguntas-fuente-referencia">
        {fuente.referencia}
        {pagina && !fuente.referencia.toLocaleLowerCase("es-CO").includes(pagina) && ` (${pagina})`}
      </p>
      {fuente.texto && <blockquote className="preguntas-cita">«{fuente.texto}»</blockquote>}
      {fuente.nota && <p className="preguntas-fuente-nota">{fuente.nota}</p>}
      {fuente.url && (
        <a className="enlace" href={fuente.url} target="_blank" rel="noreferrer">
          Abrir la fuente
        </a>
      )}
    </li>
  );
}

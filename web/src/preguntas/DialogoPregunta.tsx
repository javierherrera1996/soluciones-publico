import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode, type SyntheticEvent } from "react";
import { Boton } from "../componentes/Boton";
import { ErrorApi } from "../lib/api";
import { mensajeError } from "./consultas";
import { GRUPOS, grupoDe, letra, nombreHabilidad, TIPOS, TIPOS_FUENTE } from "./formato";
import {
  cambioDe,
  conTipo,
  fuenteVacia,
  LIMITES,
  MAX_FUENTES,
  MAX_OPCIONES,
  nuevaPregunta,
  revisar,
  valoresDe,
  valoresVacios,
  type Errores,
  type FuenteFormulario,
  type ValoresPregunta,
} from "./formulario";
import type { CambioPregunta, GrupoHabilidad, NuevaPregunta, PreguntaAdmin, TipoFuente, TipoPregunta } from "./tipos";

type Props = {
  /** La pregunta a editar, o null para crear una. */
  pregunta: PreguntaAdmin | null;
  /** Habilidades para elegir (las del motor y las que ya están en el banco). */
  habilidades: string[];
  guardando: boolean;
  /** Error del último intento, o null. */
  error: unknown;
  esDemo: boolean;
  alCrear: (nueva: NuevaPregunta) => void;
  alEditar: (cambio: CambioPregunta) => void;
  alCerrar: () => void;
};

const ID = "pregunta";
const idCampo = (clave: string) => `${ID}-${clave}`;
const idError = (clave: string) => `${ID}-${clave}-error`;

/** Campo que recibe el foco cuando la revisión encuentra un error con esa clave. */
const FOCO: Record<string, string> = { opciones: "opcion-0", correcta: "correcta-0", fuentes: "agregar-fuente" };

/** Crear o editar una pregunta en un <dialog> modal. Revisa lo básico antes de mandar; la API revisa todo. */
export function DialogoPregunta({ pregunta, habilidades, guardando, error, esDemo, alCrear, alEditar, alCerrar }: Props) {
  const dialogo = useRef<HTMLDialogElement>(null);
  const [valores, setValores] = useState<ValoresPregunta>(() => (pregunta ? valoresDe(pregunta) : valoresVacios()));
  const [intentado, setIntentado] = useState(false);
  const [sinCambios, setSinCambios] = useState(false);
  const creando = pregunta === null;
  const errores: Errores = intentado ? revisar(valores, creando) : {};
  const titulo = creando ? "Nueva pregunta" : "Editar pregunta";
  const hayError = error !== null && error !== undefined;

  useEffect(() => {
    const elemento = dialogo.current;
    if (!elemento) return;
    // jsdom (pruebas) no tiene showModal: ahí se abre sin modal.
    if (typeof elemento.showModal === "function") {
      if (!elemento.open) elemento.showModal();
    } else {
      elemento.setAttribute("open", "");
    }
    document.getElementById(idCampo("enunciado"))?.focus();
    return () => {
      if (typeof elemento.close === "function" && elemento.open) elemento.close();
    };
  }, []);

  // Si la API rechaza lo que llegó, el mensaje queda arriba de los botones: se lleva el foco ahí.
  useEffect(() => {
    if (hayError) dialogo.current?.querySelector<HTMLElement>("[data-error-api]")?.focus();
  }, [error, hayError]);

  const cambiar = (parcial: Partial<ValoresPregunta>) => {
    setSinCambios(false);
    setValores((v) => ({ ...v, ...parcial }));
  };
  const cambiarFuente = (i: number, parcial: Partial<FuenteFormulario>) =>
    cambiar({ fuentes: valores.fuentes.map((f, j) => (j === i ? { ...f, ...parcial } : f)) });
  const cambiarOpcion = (i: number, texto: string) => cambiar({ opciones: valores.opciones.map((o, j) => (j === i ? texto : o)) });

  function quitarOpcion(i: number) {
    const opciones = valores.opciones.filter((_, j) => j !== i);
    const correcta = valores.correcta === i ? 0 : valores.correcta > i ? valores.correcta - 1 : valores.correcta;
    cambiar({ opciones, correcta });
    setTimeout(() => document.getElementById(idCampo(`opcion-${Math.min(i, opciones.length - 1)}`))?.focus());
  }

  function quitarFuente(i: number) {
    const fuentes = valores.fuentes.filter((_, j) => j !== i);
    cambiar({ fuentes });
    setTimeout(() => document.getElementById(idCampo(`fuente-${Math.min(i, fuentes.length - 1)}-tipo`))?.focus());
  }

  function guardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    if (guardando) return;
    setIntentado(true);
    const encontrados = revisar(valores, creando);
    const primero = Object.keys(encontrados)[0];
    if (primero) {
      document.getElementById(idCampo(FOCO[primero] ?? primero))?.focus();
      return;
    }
    if (creando) {
      alCrear(nuevaPregunta(valores));
      return;
    }
    const cambio = cambioDe(pregunta, valores);
    if (cambio) alEditar(cambio);
    else setSinCambios(true);
  }

  const cerrarSiSePuede = () => {
    if (!guardando) alCerrar();
  };
  const alCancelarNativo = (evento: SyntheticEvent<HTMLDialogElement>) => {
    evento.preventDefault();
    cerrarSiSePuede();
  };
  const alTeclear = (evento: KeyboardEvent<HTMLDialogElement>) => {
    if (evento.key !== "Escape") return;
    evento.preventDefault();
    cerrarSiSePuede();
  };

  const esVF = valores.tipo === "verdadero_falso";
  const reintentable = hayError && error instanceof ErrorApi && error.reintentable;
  let textoGuardar = creando ? "Crear pregunta" : "Guardar cambios";
  if (guardando) textoGuardar = "Guardando…";
  else if (reintentable) textoGuardar = "Reintentar";

  return (
    <dialog
      ref={dialogo}
      className="dialogo-pregunta"
      aria-labelledby="dialogo-pregunta-titulo"
      aria-describedby="dialogo-pregunta-ayuda"
      onCancel={alCancelarNativo}
      onKeyDown={alTeclear}
    >
      <form className="dialogo-pregunta-formulario" onSubmit={guardar} noValidate>
        <header className="dialogo-pregunta-encabezado">
          <h2 id="dialogo-pregunta-titulo">{titulo}</h2>
          <p id="dialogo-pregunta-ayuda" className="secundario">
            Toda pregunta lleva al menos una fuente. Si cita un documento subido, revisamos que la cita aparezca tal cual:
            si no aparece, queda «sin cita» y no se puede aprobar.
          </p>
        </header>

        <fieldset className="preguntas-grupo-campos">
          <legend>Tipo</legend>
          <div className="preguntas-radios">
            {(Object.keys(TIPOS) as TipoPregunta[]).map((tipo) => (
              <label key={tipo} className="preguntas-radio">
                <input
                  type="radio"
                  name={idCampo("tipo")}
                  value={tipo}
                  checked={valores.tipo === tipo}
                  onChange={() => {
                    setSinCambios(false);
                    setValores((v) => conTipo(v, tipo));
                  }}
                />
                {TIPOS[tipo]}
              </label>
            ))}
          </div>
        </fieldset>

        <Campo clave="enunciado" etiqueta="Pregunta" errores={errores}>
          {(props) => (
            <textarea
              {...props}
              className="campo-texto"
              rows={3}
              maxLength={LIMITES.enunciado}
              value={valores.enunciado}
              onChange={(e) => cambiar({ enunciado: e.target.value })}
            />
          )}
        </Campo>

        <fieldset className="preguntas-grupo-campos" aria-describedby={errores.opciones || errores.correcta ? idError("opciones") : undefined}>
          <legend>Opciones · marca la correcta</legend>
          {esVF && <p className="secundario">En verdadero o falso, las opciones son fijas.</p>}
          <ol className="preguntas-opciones-campos">
            {valores.opciones.map((opcion, i) => {
              const errorOpcion = errores[`opcion-${i}`];
              return (
                <li key={i} className="preguntas-opcion-campo">
                  <input
                    id={idCampo(`correcta-${i}`)}
                    type="radio"
                    name={idCampo("correcta")}
                    checked={valores.correcta === i}
                    onChange={() => cambiar({ correcta: i })}
                    aria-label={`La correcta es la ${letra(i)}`}
                  />
                  <label htmlFor={idCampo(`opcion-${i}`)} className="preguntas-letra">
                    <span className="solo-lector">Opción </span>
                    {letra(i)}
                  </label>
                  <input
                    id={idCampo(`opcion-${i}`)}
                    className="campo-texto"
                    value={opcion}
                    readOnly={esVF}
                    maxLength={LIMITES.opcion}
                    aria-invalid={Boolean(errorOpcion)}
                    aria-describedby={errorOpcion ? idError(`opcion-${i}`) : undefined}
                    onChange={(e) => cambiarOpcion(i, e.target.value)}
                  />
                  {!esVF && valores.opciones.length > 4 && (
                    <button type="button" className="enlace" onClick={() => quitarOpcion(i)}>
                      Quitar<span className="solo-lector"> la opción {letra(i)}</span>
                    </button>
                  )}
                  <MensajeError clave={`opcion-${i}`} errores={errores} />
                </li>
              );
            })}
          </ol>
          {!esVF && valores.opciones.length < MAX_OPCIONES && (
            <button type="button" className="enlace preguntas-agregar" onClick={() => cambiar({ opciones: [...valores.opciones, ""] })}>
              + Agregar una quinta opción
            </button>
          )}
          {(errores.opciones || errores.correcta) && (
            <p id={idError("opciones")} className="preguntas-campo-error">
              {errores.opciones ?? errores.correcta}
            </p>
          )}
        </fieldset>

        <Campo clave="explicacion" etiqueta="Explicación" ayuda="Por qué la correcta es la correcta." errores={errores}>
          {(props) => (
            <textarea
              {...props}
              className="campo-texto"
              rows={3}
              maxLength={LIMITES.explicacion}
              value={valores.explicacion}
              onChange={(e) => cambiar({ explicacion: e.target.value })}
            />
          )}
        </Campo>

        <div className="preguntas-fila-campos">
          <Campo
            clave="habilidad"
            etiqueta="Habilidad"
            ayuda={`Dimensión: ${GRUPOS[grupoDe(valores.habilidad) ?? valores.grupo]}. Sale de la habilidad.`}
            errores={errores}
          >
            {(props) => (
              <select {...props} className="campo-texto" value={valores.habilidad} onChange={(e) => cambiar({ habilidad: e.target.value })}>
                <option value="">{creando ? "Elige la habilidad" : "Sin habilidad"}</option>
                {(Object.keys(GRUPOS) as GrupoHabilidad[]).map((g) => (
                  <optgroup key={g} label={GRUPOS[g]}>
                    {habilidades
                      .filter((h) => (grupoDe(h) ?? valores.grupo) === g)
                      .map((h) => (
                        <option key={h} value={h}>
                          {nombreHabilidad(h)}
                        </option>
                      ))}
                  </optgroup>
                ))}
              </select>
            )}
          </Campo>
          <Campo clave="curso" etiqueta="Curso (opcional)" errores={errores}>
            {(props) => (
              <input
                {...props}
                className="campo-texto"
                placeholder="curso-alterado"
                autoComplete="off"
                maxLength={LIMITES.curso}
                value={valores.curso}
                onChange={(e) => cambiar({ curso: e.target.value })}
              />
            )}
          </Campo>
        </div>

        <fieldset className="preguntas-grupo-campos" aria-describedby={errores.fuentes ? idError("fuentes") : undefined}>
          <legend>Fuentes</legend>
          {valores.fuentes.map((fuente, i) => (
            <fieldset key={fuente.clave} className="preguntas-fuente-campos">
              <legend>Fuente {i + 1}</legend>
              <Campo clave={`fuente-${i}-tipo`} etiqueta="Tipo" errores={errores}>
                {(props) => (
                  <select {...props} className="campo-texto" value={fuente.tipo} onChange={(e) => cambiarFuente(i, { tipo: e.target.value as TipoFuente })}>
                    {(Object.keys(TIPOS_FUENTE) as TipoFuente[]).map((t) => (
                      <option key={t} value={t}>
                        {TIPOS_FUENTE[t]}
                      </option>
                    ))}
                  </select>
                )}
              </Campo>
              <Campo clave={`fuente-${i}-referencia`} etiqueta="De dónde sale" errores={errores}>
                {(props) => (
                  <input
                    {...props}
                    className="campo-texto"
                    placeholder="Manual V3, capítulo III, página 60"
                    maxLength={LIMITES.referencia}
                    value={fuente.referencia}
                    onChange={(e) => cambiarFuente(i, { referencia: e.target.value })}
                  />
                )}
              </Campo>
              <Campo
                clave={`fuente-${i}-texto`}
                etiqueta={fuente.tipo === "otra" ? "Cita (opcional)" : "Cita tal cual"}
                ayuda={fuente.tipo === "documento" ? "Cópiala del documento sin cambiarle nada." : undefined}
                errores={errores}
              >
                {(props) => (
                  <textarea
                    {...props}
                    className="campo-texto"
                    rows={2}
                    maxLength={LIMITES.texto}
                    value={fuente.texto}
                    onChange={(e) => cambiarFuente(i, { texto: e.target.value })}
                  />
                )}
              </Campo>
              {fuente.tipo === "documento" && (
                <Campo clave={`fuente-${i}-documento`} etiqueta="Id del documento" errores={errores}>
                  {(props) => (
                    <input
                      {...props}
                      className="campo-texto"
                      autoComplete="off"
                      spellCheck={false}
                      placeholder="4d5e6f70-8192-4a3b-9c4d-5e6f7a8b9c0d"
                      value={fuente.documento_id}
                      onChange={(e) => cambiarFuente(i, { documento_id: e.target.value })}
                    />
                  )}
                </Campo>
              )}
              {valores.fuentes.length > 1 && (
                <button type="button" className="enlace" onClick={() => quitarFuente(i)}>
                  Quitar la fuente {i + 1}
                </button>
              )}
            </fieldset>
          ))}
          {valores.fuentes.length < MAX_FUENTES && (
            <button
              id={idCampo("agregar-fuente")}
              type="button"
              className="enlace preguntas-agregar"
              onClick={() => cambiar({ fuentes: [...valores.fuentes, fuenteVacia()] })}
            >
              + Agregar otra fuente
            </button>
          )}
          <MensajeError clave="fuentes" errores={errores} />
        </fieldset>

        {creando && (
          <fieldset className="preguntas-grupo-campos">
            <legend>¿Cómo queda?</legend>
            <div className="preguntas-radios">
              <label className="preguntas-radio">
                <input type="radio" name={idCampo("estado")} checked={valores.estado === "aprobada"} onChange={() => cambiar({ estado: "aprobada" })} />
                Aprobada: entra al banco de una vez
              </label>
              <label className="preguntas-radio">
                <input type="radio" name={idCampo("estado")} checked={valores.estado === "borrador"} onChange={() => cambiar({ estado: "borrador" })} />
                Borrador: la reviso después
              </label>
            </div>
          </fieldset>
        )}

        {sinCambios && (
          <p className="preguntas-nota-acciones secundario" role="status">
            No cambiaste nada todavía.
          </p>
        )}
        {hayError && (
          <p className="preguntas-error" role="alert" tabIndex={-1} data-error-api="">
            {mensajeError(error, esDemo)}
          </p>
        )}

        <div className="dialogo-pregunta-acciones">
          <Boton type="submit" disabled={guardando} aria-busy={guardando}>
            {textoGuardar}
          </Boton>
          <Boton variante="secundario" onClick={cerrarSiSePuede} disabled={guardando}>
            Cancelar
          </Boton>
        </div>
      </form>
    </dialog>
  );
}

type PropsControl = { id: string; "aria-invalid": boolean; "aria-describedby"?: string };

/** Etiqueta, ayuda, control y error de un campo, con los atributos ARIA en su sitio. */
function Campo({
  clave,
  etiqueta,
  ayuda,
  errores,
  children,
}: {
  clave: string;
  etiqueta: string;
  ayuda?: string;
  errores: Errores;
  children: (props: PropsControl) => ReactNode;
}) {
  const error = errores[clave];
  const idAyuda = `${idCampo(clave)}-ayuda`;
  const describe = [ayuda && idAyuda, error && idError(clave)].filter(Boolean).join(" ");
  return (
    <div className="preguntas-campo">
      <label htmlFor={idCampo(clave)} className="preguntas-etiqueta">
        {etiqueta}
      </label>
      {ayuda && (
        <p id={idAyuda} className="preguntas-ayuda">
          {ayuda}
        </p>
      )}
      {children({ id: idCampo(clave), "aria-invalid": Boolean(error), "aria-describedby": describe || undefined })}
      <MensajeError clave={clave} errores={errores} />
    </div>
  );
}

function MensajeError({ clave, errores }: { clave: string; errores: Errores }) {
  const error = errores[clave];
  if (!error) return null;
  return (
    <p id={idError(clave)} className="preguntas-campo-error">
      {error}
    </p>
  );
}

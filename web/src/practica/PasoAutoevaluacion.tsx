import { useId, useRef, useState, type FormEvent } from "react";
import { Boton } from "../componentes/Boton";
import { Tarjeta } from "../componentes/Tarjeta";
import { clases } from "../componentes/clases";
import { MENSAJE_INESPERADO } from "../lib/api";
import type { EstadoJuego } from "../lib/tipos";
import { useGuardarAutoevaluacion } from "./consultas";
import { EncabezadoPaso } from "./piezas";
import { OPCIONES } from "./textos";
import type { Autoevaluacion, IdCriterio, Puntaje, RespuestaCreada } from "./tipos";
import "./practica.css";

type Props = {
  texto: string;
  creada: RespuestaCreada;
  alGuardar: (estado: EstadoJuego) => void;
  alSalir: () => void;
};

/**
 * 03a · Autoevaluación: tu respuesta junto a la respuesta modelo y, por criterio, No / A medias / Sí
 * con las anclas de la rúbrica (SPEC §7). «Guardar» llama a POST /v1/respuestas/{id}/autoevaluacion.
 */
export function PasoAutoevaluacion({ texto, creada, alGuardar, alSalir }: Props) {
  const guardar = useGuardarAutoevaluacion();
  const { criterios } = creada.rubrica;
  const [valores, setValores] = useState<Partial<Record<IdCriterio, Puntaje>>>({});
  const [faltan, setFaltan] = useState<string[]>([]);
  const formularioRef = useRef<HTMLFormElement>(null);
  const id = useId();

  function elegir(criterio: IdCriterio, valor: Puntaje) {
    setValores((actuales) => ({ ...actuales, [criterio]: valor }));
    setFaltan((lista) => lista.filter((nombre) => nombre !== criterios.find((c) => c.id === criterio)?.nombre));
  }

  function alEnviarFormulario(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    if (guardar.isPending) return;
    const pendientes = criterios.filter((c) => valores[c.id] === undefined);
    setFaltan(pendientes.map((c) => c.nombre));
    if (pendientes.length > 0) {
      // Lleva el foco a la primera opción del primer criterio sin marcar.
      formularioRef.current?.querySelector<HTMLInputElement>(`input[name="${id}-${pendientes[0].id}"]`)?.focus();
      return;
    }
    const autoevaluacion = Object.fromEntries(criterios.map((c) => [c.id, valores[c.id]])) as Autoevaluacion;
    guardar.mutate({ respuestaId: creada.respuesta_id, autoevaluacion }, { onSuccess: alGuardar });
  }

  return (
    <div className="paso">
      <EncabezadoPaso paso={2} nombrePaso="califícate" titulo="Califícate" alSalir={alSalir} />

      <div className="respuestas">
        <Tarjeta aria-labelledby={`${id}-tuya`}>
          <h2 id={`${id}-tuya`} className="respuesta-titulo">
            Tu respuesta
          </h2>
          <p className="texto-respuesta">{texto}</p>
        </Tarjeta>
        <Tarjeta tono="azul" aria-labelledby={`${id}-modelo`}>
          <h2 id={`${id}-modelo`} className="respuesta-titulo">
            Respuesta modelo
          </h2>
          <p className="texto-respuesta">{creada.respuesta_modelo}</p>
        </Tarjeta>
      </div>

      <form ref={formularioRef} className="rubrica" onSubmit={alEnviarFormulario} noValidate aria-labelledby={`${id}-rubrica`}>
        <div className="rubrica-encabezado">
          <h2 id={`${id}-rubrica`}>¿Cuánto cumpliste cada criterio?</h2>
          <p className="secundario">Compara tu respuesta con la modelo y marca con honestidad: así aprendes más.</p>
        </div>

        {criterios.map((criterio) => (
          <fieldset key={criterio.id} className="criterio">
            <legend>{criterio.nombre}</legend>
            <div className="opciones">
              {OPCIONES.map((opcion) => (
                <label key={opcion.clave} className={clases("opcion", `opcion-${opcion.tono}`)}>
                  <input
                    type="radio"
                    className="opcion-input"
                    name={`${id}-${criterio.id}`}
                    value={opcion.clave}
                    checked={valores[criterio.id] === opcion.valor}
                    onChange={() => elegir(criterio.id, opcion.valor)}
                    disabled={guardar.isPending}
                  />
                  <span className="opcion-caja">
                    <span className="opcion-circulo" aria-hidden="true" />
                    <span className="opcion-nombre">
                      {opcion.nombre} <span className="opcion-cifra">{opcion.cifra}</span>
                    </span>{" "}
                    <span className="opcion-ancla">{criterio.anclas[opcion.clave]}</span>
                  </span>
                </label>
              ))}
            </div>
          </fieldset>
        ))}

        {faltan.length > 0 && (
          <p className="aviso" role="alert">
            Marca una opción en cada criterio. Te falta: {faltan.join(", ")}.
          </p>
        )}
        {guardar.isError && (
          <div className="aviso" role="alert">
            <strong>No pudimos guardar tu autoevaluación.</strong>{" "}
            {guardar.error instanceof Error ? guardar.error.message : MENSAJE_INESPERADO}
          </div>
        )}
        <div className="paso-acciones">
          <Boton type="submit" disabled={guardar.isPending}>
            {guardar.isPending ? "Guardando…" : "Guardar"}
          </Boton>
        </div>
      </form>
    </div>
  );
}

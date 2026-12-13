import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { Tarjeta } from "../componentes/Tarjeta";
import { useSesion } from "../sesion/sesion";
import { CANALES, reiniciarBienvenida, type Canal } from "./almacen";
import { fechaLarga, problemaNombre, useGuardarRegistro, useRegistro, useRetirarAutorizacion, type Registro } from "./registro";
import "./onboarding.css";

/**
 * Bloques de Perfil (solo usuarios), sobre GET/PUT /v1/yo/registro:
 * - «Mis datos»: nombre, entidad y canal.
 * - «Autorización de datos» (Ley 1581 de 2012): autorizar o retirar, con la fecha; y «Ver de nuevo la bienvenida».
 */
export function AutorizacionDatos() {
  const { perfil } = useSesion();
  const registro = useRegistro();
  if (!perfil || perfil.rol !== "usuario") return null;
  if (registro.isPending) return null;
  if (!registro.data) {
    return (
      <Tarjeta className="autorizacion-datos" aria-label="Autorización de datos">
        <h2>Autorización de datos</h2>
        <p className="secundario">No pudimos cargar tu registro. Intenta de nuevo en un momento.</p>
      </Tarjeta>
    );
  }
  return (
    <>
      <MisDatos registro={registro.data} />
      <BloqueAutorizacion registro={registro.data} />
    </>
  );
}

function MisDatos({ registro }: { registro: Registro }) {
  const { perfil } = useSesion();
  const guardar = useGuardarRegistro();
  const [nombre, setNombre] = useState(registro.nombre ?? perfil?.nombre ?? "");
  const [entidad, setEntidad] = useState(registro.entidad && registro.entidades.includes(registro.entidad) ? registro.entidad : "");
  const [canal, setCanal] = useState<Canal | "">(registro.canal ?? "");
  const [guardado, setGuardado] = useState(false);
  const problema = problemaNombre(nombre);

  function enviar(e: FormEvent) {
    e.preventDefault();
    setGuardado(false);
    if (problema) return;
    guardar.mutate(
      {
        nombre: nombre.trim(),
        entidad: entidad || null,
        canal: canal || null,
        autoriza: registro.autoriza,
        version_texto: registro.autoriza ? registro.texto.version : null,
      },
      { onSuccess: () => setGuardado(true) },
    );
  }

  return (
    <Tarjeta className="mis-datos" aria-label="Mis datos">
      <h2>Mis datos</h2>
      <form onSubmit={enviar} noValidate>
        <label className="bienvenida-campo">
          <span>Tu nombre</span>
          <input value={nombre} onChange={(e) => setNombre(e.target.value)} maxLength={80} autoComplete="name" aria-invalid={problema ? true : undefined} />
        </label>
        {problema && nombre !== "" && <p className="bienvenida-error">{problema}</p>}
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
        <div className="autorizacion-acciones">
          <button type="submit" className="boton-pequeno boton-pequeno-principal" disabled={guardar.isPending || !!problema}>
            {guardar.isPending ? "Guardando…" : "Guardar mis datos"}
          </button>
          {guardado && <span role="status" className="secundario">✓ Guardado</span>}
        </div>
        {guardar.isError && <p className="bienvenida-error" role="alert">{guardar.error.message}</p>}
      </form>
    </Tarjeta>
  );
}

function BloqueAutorizacion({ registro }: { registro: Registro }) {
  const { perfil } = useSesion();
  const navegar = useNavigate();
  const guardar = useGuardarRegistro();
  const retirar = useRetirarAutorizacion();
  if (!perfil) return null;
  const canal = CANALES.find((c) => c.valor === registro.canal)?.etiqueta;
  const nombre = registro.nombre ?? perfil.nombre ?? "";
  const error = guardar.error ?? retirar.error;

  function autorizar() {
    if (problemaNombre(nombre)) {
      // Sin un nombre válido no se puede guardar: que lo complete en la bienvenida.
      reiniciarBienvenida(perfil!.id);
      navegar("/sesion");
      return;
    }
    guardar.mutate({ nombre, entidad: registro.entidad, canal: registro.canal, autoriza: true, version_texto: registro.texto.version });
  }

  return (
    <Tarjeta className="autorizacion-datos" aria-label="Autorización de datos">
      <h2>Autorización de datos</h2>
      {registro.autoriza ? (
        <p className="secundario">
          <span className="autorizacion-estado autorizacion-ok">✓ Autorizada</span>
          {registro.autorizado_en && <> el {fechaLarga(registro.autorizado_en)}</>}. Tus datos se usan solo para tu práctica y
          para resultados agregados; nunca para evaluarte.
        </p>
      ) : registro.version_texto && registro.autorizado_en ? (
        <p className="secundario">
          <span className="autorizacion-estado autorizacion-pendiente">Retirada</span> el {fechaLarga(registro.autorizado_en)}.
          Puedes volver a autorizar cuando quieras.
        </p>
      ) : (
        <p className="secundario">
          <span className="autorizacion-estado autorizacion-pendiente">Pendiente</span> Aún no autorizas el tratamiento de tus
          datos personales (Ley 1581 de 2012).
        </p>
      )}
      <p className="secundario">{registro.texto.resumen}</p>
      <details className="bienvenida-texto">
        <summary>Ver texto completo</summary>
        <p>{registro.texto.completo}</p>
      </details>
      {(registro.entidad || canal) && (
        <p className="secundario">{[registro.entidad, canal && `Canal ${canal.toLowerCase()}`].filter(Boolean).join(" · ")}</p>
      )}
      <div className="autorizacion-acciones">
        {registro.autoriza ? (
          <button type="button" className="boton-pequeno" disabled={retirar.isPending} onClick={() => retirar.mutate()}>
            Retirar autorización
          </button>
        ) : (
          <button type="button" className="boton-pequeno boton-pequeno-principal" disabled={guardar.isPending} onClick={autorizar}>
            Autorizo el tratamiento de mis datos
          </button>
        )}
        <button
          type="button"
          className="boton-pequeno"
          onClick={() => {
            reiniciarBienvenida(perfil.id);
            navegar("/sesion");
          }}
        >
          Ver de nuevo la bienvenida
        </button>
      </div>
      {error && <p className="bienvenida-error" role="alert">{error.message}</p>}
    </Tarjeta>
  );
}

import { useEffect, useId, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Boton } from "../componentes/Boton";
import { ErrorCorreo, MENSAJES_CORREO, motivoDeError } from "../lib/supabase";
import { useSesion } from "../sesion/sesion";

type Pestana = "entrar" | "crear";

export const CLAVE_MIN = 8;
export const MENSAJE_CONFIRMAR = "Te enviamos un correo para confirmar tu cuenta. Ábrelo y vuelve aquí para entrar.";

const PESTANAS: { id: Pestana; etiqueta: string }[] = [
  { id: "entrar", etiqueta: "Entrar" },
  { id: "crear", etiqueta: "Crear cuenta" },
];

type Props = {
  /** Otro botón de la pantalla está trabajando (demo, Google o Microsoft). */
  ocupado: boolean;
  /** Avisa a la pantalla que el formulario empezó a trabajar (true) o terminó sin entrar (false). */
  alTrabajar: (trabajando: boolean) => void;
};

/**
 * «Entrar con correo»: botón con borde que despliega, en el mismo lugar, un formulario compacto con dos pestañas.
 * Entrar llama signInWithPassword; Crear cuenta llama signUp. Si signUp trae sesión (confirmación apagada), las
 * guardas siguen y la bienvenida pide nombre, entidad y autorización; si no, se pide confirmar el correo.
 * No hay «¿Olvidaste tu contraseña?»: depende del envío de correos (queda para después).
 */
export function IngresoCorreo({ ocupado, alTrabajar }: Props) {
  const { entrarConCorreo, crearCuenta } = useSesion();
  const id = useId();
  const [abierto, setAbierto] = useState(false);
  const [pestana, setPestana] = useState<Pestana>("entrar");
  const [correo, setCorreo] = useState("");
  const [clave, setClave] = useState("");
  const [verClave, setVerClave] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<{ texto: string; campo: "correo" | "clave" | null } | null>(null);
  const [confirmar, setConfirmar] = useState(false);
  const formulario = useRef<HTMLFormElement>(null);
  const campoCorreo = useRef<HTMLInputElement>(null);
  const pestanas = useRef<Record<Pestana, HTMLButtonElement | null>>({ entrar: null, crear: null });

  // Al abrir: en celular baja con suavidad hasta el formulario y pone el foco en el correo.
  useEffect(() => {
    if (!abierto) return;
    const celular = window.matchMedia?.("(max-width: 1023px)").matches ?? false;
    const quieto = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
    if (celular) formulario.current?.scrollIntoView?.({ behavior: quieto ? "auto" : "smooth", block: "start" });
    campoCorreo.current?.focus({ preventScroll: true });
  }, [abierto]);

  function cambiarPestana(nueva: Pestana, enfocar = false) {
    setPestana(nueva);
    setError(null);
    if (enfocar) pestanas.current[nueva]?.focus();
  }

  // Patrón de pestañas: flechas izquierda/derecha, Inicio y Fin.
  function teclaEnPestanas(e: KeyboardEvent<HTMLDivElement>) {
    const teclas: Record<string, Pestana | undefined> = {
      ArrowLeft: pestana === "entrar" ? "crear" : "entrar",
      ArrowRight: pestana === "entrar" ? "crear" : "entrar",
      Home: "entrar",
      End: "crear",
    };
    const nueva = teclas[e.key];
    if (!nueva) return;
    e.preventDefault();
    cambiarPestana(nueva, true);
  }

  function validar(): { texto: string; campo: "correo" | "clave" } | null {
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(correo.trim())) return { texto: "Escribe tu correo completo, con @ y dominio.", campo: "correo" };
    if (!clave) return { texto: "Escribe tu contraseña.", campo: "clave" };
    if (pestana === "crear" && clave.length < CLAVE_MIN) {
      return { texto: `La contraseña debe tener al menos ${CLAVE_MIN} caracteres.`, campo: "clave" };
    }
    return null;
  }

  async function enviar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (enviando || ocupado) return;
    const problema = validar();
    setError(problema);
    if (problema) return;
    setConfirmar(false);
    setEnviando(true);
    alTrabajar(true);
    try {
      if (pestana === "entrar") {
        if (!entrarConCorreo) throw new ErrorCorreo("no_configurado");
        // Si sale bien, cambia la sesión y las guardas llevan a /sesion; el botón queda cargando hasta entonces.
        await entrarConCorreo(correo, clave);
        return;
      }
      if (!crearCuenta) throw new ErrorCorreo("no_configurado");
      const { conSesion } = await crearCuenta(correo, clave);
      if (conSesion) return;
      setConfirmar(true);
      setClave("");
      setPestana("entrar");
    } catch (err) {
      console.error(err);
      const motivo = motivoDeError(err);
      setError({ texto: MENSAJES_CORREO[motivo], campo: motivo === "clave_debil" ? "clave" : null });
    }
    setEnviando(false);
    alTrabajar(false);
  }

  const idPanel = `${id}-panel`;
  const idError = `${id}-error`;
  const idAyuda = `${id}-ayuda`;
  const crear = pestana === "crear";
  const bloqueado = enviando || ocupado;

  return (
    <div className="ingreso-correo">
      <Boton
        variante="secundario"
        className="boton-proveedor"
        icono={<IconoCorreo />}
        onClick={() => setAbierto((a) => !a)}
        disabled={bloqueado}
        aria-expanded={abierto}
        aria-controls={abierto ? `${id}-formulario` : undefined}
      >
        Entrar con correo
      </Boton>

      {abierto && (
        <form ref={formulario} id={`${id}-formulario`} className="ingreso-correo-formulario" onSubmit={(e) => void enviar(e)} noValidate>
          <div className="ingreso-pestanas" role="tablist" aria-label="Entrar o crear cuenta con correo" onKeyDown={teclaEnPestanas}>
            {PESTANAS.map((p) => (
              <button
                key={p.id}
                ref={(el) => {
                  pestanas.current[p.id] = el;
                }}
                type="button"
                role="tab"
                id={`${id}-${p.id}`}
                aria-selected={pestana === p.id}
                aria-controls={idPanel}
                tabIndex={pestana === p.id ? 0 : -1}
                className="ingreso-pestana"
                onClick={() => cambiarPestana(p.id)}
                disabled={enviando}
              >
                {p.etiqueta}
              </button>
            ))}
          </div>

          <div id={idPanel} role="tabpanel" aria-labelledby={`${id}-${pestana}`} className="ingreso-correo-campos">
            {confirmar && (
              <p className="ingreso-correo-aviso" role="status" aria-live="polite">
                {MENSAJE_CONFIRMAR}
              </p>
            )}
            {error && (
              <p id={idError} className="aviso-error" role="alert" aria-live="assertive">
                {error.texto}
              </p>
            )}

            <label className="ingreso-campo" htmlFor={`${id}-correo`}>
              Correo
            </label>
            <input
              ref={campoCorreo}
              id={`${id}-correo`}
              className="ingreso-entrada"
              type="email"
              name="email"
              autoComplete="email"
              autoCapitalize="none"
              spellCheck={false}
              value={correo}
              onChange={(e) => setCorreo(e.target.value)}
              aria-invalid={error?.campo === "correo" || undefined}
              aria-describedby={error?.campo === "correo" ? idError : undefined}
              disabled={enviando}
            />

            <label className="ingreso-campo" htmlFor={`${id}-clave`}>
              Contraseña
            </label>
            <div className="ingreso-clave">
              <input
                id={`${id}-clave`}
                className="ingreso-entrada"
                type={verClave ? "text" : "password"}
                name="password"
                autoComplete={crear ? "new-password" : "current-password"}
                autoCapitalize="none"
                spellCheck={false}
                minLength={crear ? CLAVE_MIN : undefined}
                value={clave}
                onChange={(e) => setClave(e.target.value)}
                aria-invalid={error?.campo === "clave" || undefined}
                aria-describedby={[crear ? idAyuda : null, error?.campo === "clave" ? idError : null].filter(Boolean).join(" ") || undefined}
                disabled={enviando}
              />
              <button
                type="button"
                className="ingreso-ver-clave"
                onClick={() => setVerClave((v) => !v)}
                aria-pressed={verClave}
                aria-label={verClave ? "Ocultar contraseña" : "Mostrar contraseña"}
              >
                {verClave ? "Ocultar" : "Mostrar"}
              </button>
            </div>
            {crear && (
              <p id={idAyuda} className="ingreso-ayuda">
                Al menos {CLAVE_MIN} caracteres
              </p>
            )}

            <Boton type="submit" variante="secundario" className="ingreso-correo-enviar" disabled={bloqueado} aria-busy={enviando}>
              {enviando ? (crear ? "Creando cuenta…" : "Entrando…") : crear ? "Crear cuenta" : "Entrar"}
            </Boton>
          </div>
        </form>
      )}
    </div>
  );
}

function IconoCorreo() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
      <rect x="3" y="5" width="18" height="14" rx="2" />
      <path d="m3 7 9 6 9-6" />
    </svg>
  );
}

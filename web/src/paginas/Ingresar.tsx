import { useState } from "react";
import { Boton } from "../componentes/Boton";
import { LogoGoogle, LogoMicrosoft } from "../componentes/Logos";
import { Pill } from "../componentes/Pill";
import { config } from "../config";
import { MENSAJE_DEMO_NO_DISPONIBLE } from "../lib/demo";
import { entrarConProveedor, IngresoNoConfigurado, type ProveedorOAuth } from "../lib/supabase";
import type { Rol } from "../lib/tipos";
import { useSesion } from "../sesion/sesion";
import "./paginas.css";
import "./ingresar.css";

const BENEFICIOS = [
  { icono: <IconoReloj />, titulo: "5 minutos al día", texto: "Calentamiento, reto y bonus: una práctica corta que cabe en tu jornada." },
  { icono: <IconoManual />, titulo: "Basado en el Manual", texto: "Juegos hechos con el Manual de Servicio a la Ciudadanía." },
  { icono: <IconoEscudo />, titulo: "Sin evaluaciones", texto: "No sirve para evaluar a nadie: practicas sin riesgo y a tu ritmo." },
];

/** Botón que está trabajando: un proveedor (Google o Microsoft) o una cuenta demo. */
type Opcion = ProveedorOAuth | Rol;

/**
 * 00 · Ingreso (SPEC §14 y §15), estilo «Azul vidrio». Héroe corto con qué es Cuidadores Play, 3 beneficios y la
 * tarjeta de ingreso: «Probar como usuario» es el botón principal de la demo; el panel admin (demo) queda como enlace
 * discreto. En computador, héroe a la izquierda e ingreso a la derecha; en celular, una columna.
 * Después de entrar, las guardas piden GET /v1/yo y llevan a /sesion o /panel.
 */
export function Ingresar() {
  const { entrarDemo, aviso, descartarAviso } = useSesion();
  const [entrando, setEntrando] = useState<Opcion | null>(null);
  const [error, setError] = useState<string | null>(null);
  const mensaje = error ?? aviso ?? null;

  function empezar(opcion: Opcion) {
    setError(null);
    descartarAviso?.();
    setEntrando(opcion);
  }

  async function entrarCon(proveedor: ProveedorOAuth) {
    empezar(proveedor);
    try {
      // Si sale bien, el navegador se va a Google o Microsoft y vuelve a la raíz con ?code=.
      await entrarConProveedor(proveedor);
    } catch (e) {
      console.error(e);
      setError(
        e instanceof IngresoNoConfigurado
          ? "El ingreso todavía no está configurado en esta versión. Prueba la demo o vuelve más tarde."
          : "No pudimos abrir el ingreso. Intenta de nuevo.",
      );
      setEntrando(null);
    }
  }

  async function probar(rol: Rol) {
    empezar(rol);
    try {
      if (!entrarDemo) throw new Error("Esta versión no tiene cómo abrir la demo (faltan Supabase y los mocks).");
      // Si sale bien, cambia la sesión y las guardas siguen; el botón queda cargando hasta entonces.
      await entrarDemo(rol);
    } catch (e) {
      console.error(e);
      setError(MENSAJE_DEMO_NO_DISPONIBLE);
      setEntrando(null);
    }
  }

  const ocupado = entrando !== null;
  const proveedores = config.ingresoMicrosoft ? "de Google o de Microsoft" : "de Google";

  return (
    <div className="ingreso">
      <section className="ingreso-heroe" aria-labelledby="titulo-app">
        <Pill color="azul" className="ingreso-pill">
          GovTech 2026 · Alcaldía de Bogotá
        </Pill>
        <h1 id="titulo-app" className="ingreso-titulo">
          Cuidadores Play
        </h1>
        <p className="ingreso-frase">Práctica diaria de 5 minutos para servidores públicos de atención a la ciudadanía.</p>
        <p className="ingreso-subfrase">
          Juegos basados en el Manual de Servicio a la Ciudadanía. No sirve para evaluar a nadie: es para practicar.
        </p>
      </section>

      <ul className="ingreso-beneficios" aria-label="Beneficios">
        {BENEFICIOS.map((b) => (
          <li key={b.titulo} className="ingreso-beneficio">
            <span className="ingreso-beneficio-icono" aria-hidden="true">
              {b.icono}
            </span>
            <div>
              <h2>{b.titulo}</h2>
              <p className="secundario">{b.texto}</p>
            </div>
          </li>
        ))}
      </ul>

      <section className="ingreso-formulario" aria-labelledby="titulo-ingreso">
        <h2 id="titulo-ingreso" className="ingreso-formulario-titulo">
          Entra a practicar
        </h2>

        {mensaje && (
          <p className="aviso-error" role="alert">
            {mensaje}
          </p>
        )}

        <Boton onClick={() => void probar("usuario")} disabled={ocupado} aria-busy={entrando === "usuario"}>
          {entrando === "usuario" ? "Entrando…" : "Probar como usuario"}
        </Boton>
        <p className="ingreso-nota">Cuenta de prueba con datos ficticios. Ningún dato es de ciudadanos reales.</p>

        <div className="ingreso-separador" role="presentation">
          <span>o entra con tu cuenta</span>
        </div>
        <Boton
          variante="secundario"
          className="boton-proveedor"
          icono={<LogoGoogle />}
          onClick={() => void entrarCon("google")}
          disabled={ocupado}
          aria-busy={entrando === "google"}
        >
          {entrando === "google" ? "Abriendo Google…" : "Entrar con Google"}
        </Boton>
        {config.ingresoMicrosoft && (
          <Boton
            variante="secundario"
            className="boton-proveedor"
            icono={<LogoMicrosoft />}
            onClick={() => void entrarCon("azure")}
            disabled={ocupado}
            aria-busy={entrando === "azure"}
          >
            {entrando === "azure" ? "Abriendo Microsoft…" : "Entrar con Microsoft"}
          </Boton>
        )}
        <p className="ingreso-ayuda">
          Entras con tu cuenta {proveedores}. La primera vez quedas como usuario; un admin puede cambiar tu rol.
        </p>

        <p className="ingreso-admin">
          ¿Eres de la Secretaría?{" "}
          <button
            type="button"
            className="ingreso-admin-enlace"
            onClick={() => void probar("admin")}
            disabled={ocupado}
            aria-busy={entrando === "admin"}
          >
            {entrando === "admin" ? "Entrando…" : "Ver panel de administración (demo)"}
          </button>
        </p>
      </section>
    </div>
  );
}

const svg = { width: 24, height: 24, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round" } as const;

function IconoReloj() {
  return (
    <svg {...svg}>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3 2" />
    </svg>
  );
}
function IconoManual() {
  return (
    <svg {...svg}>
      <path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z" />
      <path d="M4 21V5M9 7h6M9 11h6" />
    </svg>
  );
}
function IconoEscudo() {
  return (
    <svg {...svg}>
      <path d="M12 3l8 3v6c0 4.5-3.4 8.2-8 9-4.6-.8-8-4.5-8-9V6z" />
      <path d="M9 12l2 2 4-4" />
    </svg>
  );
}

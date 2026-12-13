import { useState } from "react";
import { Boton } from "../componentes/Boton";
import { Marca } from "../componentes/Marca";
import { LogoGoogle, LogoMicrosoft } from "../componentes/Logos";
import { config } from "../config";
import { MENSAJE_DEMO_NO_DISPONIBLE } from "../lib/demo";
import { entrarConProveedor, IngresoNoConfigurado, type ProveedorOAuth } from "../lib/supabase";
import type { Rol } from "../lib/tipos";
import { useSesion } from "../sesion/sesion";
import { IngresoCorreo } from "./IngresoCorreo";
import "./paginas.css";
import "./ingresar.css";

const SENALES = [
  { icono: <IconoManual />, texto: "Basado en el Manual" },
  { icono: <IconoReloj />, texto: "5 min al día" },
  { icono: <IconoEscudo />, texto: "No evalúa tu desempeño" },
];

/** Botón que está trabajando: un proveedor (Google o Microsoft), una cuenta demo o el formulario de correo. */
type Opcion = ProveedorOAuth | Rol | "correo";

/**
 * 00 · Ingreso (SPEC §14 y §15), pantalla partida al estilo «Sign up split arrow» de Untitled UI, en «Azul vidrio».
 * Izquierda: logo y formulario angosto; «Probar como usuario» es el botón principal de la demo, Google y Microsoft van
 * con borde, «Entrar con correo» despliega ahí mismo el formulario de correo (IngresoCorreo) y el panel admin (demo)
 * queda como enlace discreto. Derecha: panel azul con una ilustración generada con IA,
 * el titular y 3 señales; una flecha curva une los dos lados. Por debajo de 1024 px, el panel es una franja arriba.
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

  return (
    <main className="ingreso">
      <p className="ingreso-logo">
        <Marca />
      </p>

      <section className="ingreso-formulario" aria-labelledby="titulo-ingreso">
        <header className="ingreso-encabezado">
          <h1 id="titulo-ingreso" className="ingreso-titulo">
            Entra a practicar
          </h1>
          <p className="ingreso-lema">5 minutos al día para atender mejor a la ciudadanía</p>
        </header>

        {mensaje && (
          <p className="aviso-error" role="alert">
            {mensaje}
          </p>
        )}

        <div className="ingreso-principal">
          <Boton onClick={() => void probar("usuario")} disabled={ocupado} aria-busy={entrando === "usuario"}>
            {entrando === "usuario" ? "Entrando…" : "Probar como usuario"}
          </Boton>
          <FlechaCurva />
        </div>

        <div className="ingreso-separador" role="presentation">
          <span>o entra con tu cuenta</span>
        </div>
        <div className="ingreso-proveedores">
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
          <IngresoCorreo
            ocupado={ocupado && entrando !== "correo"}
            alTrabajar={(trabajando) => (trabajando ? empezar("correo") : setEntrando(null))}
          />
        </div>

        <footer className="ingreso-pie">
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
          <p className="ingreso-nota">Cuenta de prueba con datos ficticios</p>
        </footer>
      </section>

      <aside className="ingreso-panel" aria-labelledby="titular-panel">
        <img className="ingreso-panel-imagen" src="/preguntas/fila-prioritaria.webp" alt="" width={1200} height={670} />
        <p className="ingreso-credito">Imagen generada con IA</p>
        <div className="ingreso-panel-texto">
          <span className="ingreso-destello" aria-hidden="true">
            <Destello />
            <Destello />
            <Destello />
          </span>
          <h2 id="titular-panel" className="ingreso-titular">
            Cada conversación construye confianza.
          </h2>
          <p className="ingreso-subtitulo">
            Practica con casos reales del Manual de Servicio a la Ciudadanía. Sin evaluaciones: es para aprender.
          </p>
          <ul className="ingreso-senales" aria-label="Así es ConfiApp">
            {SENALES.map((s) => (
              <li key={s.texto}>
                <span className="ingreso-senal-icono" aria-hidden="true">
                  {s.icono}
                </span>
                {s.texto}
              </li>
            ))}
          </ul>
        </div>
      </aside>
    </main>
  );
}

/** Destello de cuatro puntas (✦), como el de la referencia. */
function Destello() {
  return (
    <svg viewBox="0 0 24 24" focusable="false">
      <path fill="currentColor" d="M12 0c.7 6.6 4.9 10.9 12 12-7.1 1.1-11.3 5.4-12 12-.7-6.6-4.9-10.9-12-12C7.1 10.9 11.3 6.6 12 0z" />
    </svg>
  );
}

/**
 * Flecha curva hecha a mano, con rizo: sale del panel azul y apunta a «Probar como usuario». Solo en computador
 * (1024 px o más); se dibuja al cargar y queda quieta con «reducir movimiento». Es decorativa.
 */
function FlechaCurva() {
  return (
    <svg className="ingreso-flecha" viewBox="0 0 240 140" fill="none" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id="ingreso-flecha-color" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" className="ingreso-flecha-inicio" />
          <stop offset="0.55" className="ingreso-flecha-medio" />
          <stop offset="1" className="ingreso-flecha-fin" />
        </linearGradient>
      </defs>
      <path
        className="ingreso-flecha-trazo"
        pathLength={1}
        stroke="url(#ingreso-flecha-color)"
        d="M232 6C238 58 204 112 158 120 120 127 104 86 130 76 158 66 166 112 124 126 82 140 44 52 9 41"
      />
      <path className="ingreso-flecha-punta" pathLength={1} stroke="url(#ingreso-flecha-color)" d="M18 54 8 41 23 35" />
    </svg>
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

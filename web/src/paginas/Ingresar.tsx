import { useState } from "react";
import { Boton } from "../componentes/Boton";
import { LogoGoogle, LogoMicrosoft } from "../componentes/Logos";
import { Pill } from "../componentes/Pill";
import { Tarjeta } from "../componentes/Tarjeta";
import { config } from "../config";
import { MENSAJE_DEMO_NO_DISPONIBLE } from "../lib/demo";
import { entrarConProveedor, IngresoNoConfigurado, type ProveedorOAuth } from "../lib/supabase";
import type { Rol } from "../lib/tipos";
import { useSesion } from "../sesion/sesion";
import "./paginas.css";
import "./ingresar.css";

const PRESENTACION = [
  { titulo: "Reel del día", texto: "Un video corto sobre lo que más te cuesta." },
  { titulo: "Ciudadano simulado", texto: "Practica sin riesgo con una IA que responde como un ciudadano." },
  { titulo: "Tu progreso", texto: "Racha, liga semanal y dominio por habilidad." },
];

/** Botón que está trabajando: un proveedor (Google o Microsoft) o una cuenta demo. */
type Opcion = ProveedorOAuth | Rol;

/**
 * 00 · Ingreso (SPEC §14 y §15). En computador, presentación a la izquierda y formulario a la derecha;
 * en celular, una columna. Después de entrar, las guardas piden GET /v1/yo y llevan a /inicio o /panel.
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
      <section className="ingreso-presentacion">
        <Pill color="verde" className="solo-web">
          GovTech 2026 · Alcaldía de Bogotá
        </Pill>
        <h1 className="ingreso-titulo">Cuidadores Play</h1>
        <p className="ingreso-frase solo-web">Lo que se aprende en Cuidadores de la Confianza, practicado 5 minutos cada día.</p>
        <p className="ingreso-frase ingreso-solo-celular">Practica 5 minutos al día y atiende mejor a la ciudadanía.</p>
        <ul className="ingreso-tarjetas solo-web">
          {PRESENTACION.map((p) => (
            <Tarjeta como="li" key={p.titulo}>
              <h2>{p.titulo}</h2>
              <p className="secundario">{p.texto}</p>
            </Tarjeta>
          ))}
        </ul>
      </section>

      <section className="ingreso-formulario" aria-labelledby="titulo-ingreso">
        <div className="ingreso-encabezado">
          <h2 id="titulo-ingreso" className="ingreso-formulario-titulo">
            Entra a tu cuenta
          </h2>
          <p className="secundario solo-web">Los usuarios practican cada día. Los admin ven el panel y gestionan personas y casos.</p>
        </div>

        {mensaje && (
          <p className="aviso-error" role="alert">
            {mensaje}
          </p>
        )}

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
        <p className="ingreso-ayuda ingreso-solo-celular">
          Entras con tu cuenta {proveedores}. La primera vez quedas como usuario; un admin puede cambiar tu rol.
        </p>

        <div className="ingreso-separador" role="presentation">
          <span>o prueba la demo</span>
        </div>
        <Boton variante="secundario" onClick={() => void probar("usuario")} disabled={ocupado} aria-busy={entrando === "usuario"}>
          {entrando === "usuario" ? "Entrando…" : "Probar como usuario"}
        </Boton>
        <Boton variante="secundario" onClick={() => void probar("admin")} disabled={ocupado} aria-busy={entrando === "admin"}>
          {entrando === "admin" ? "Entrando…" : "Probar como admin"}
        </Boton>
        <p className="ingreso-nota">Cuentas de prueba con datos ficticios. Ningún dato es de ciudadanos reales.</p>
      </section>
    </div>
  );
}

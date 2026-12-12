import { useEffect, useRef, type KeyboardEvent, type SyntheticEvent } from "react";
import { Boton } from "../componentes/Boton";
import { ErrorApi } from "../lib/api";
import type { Rol } from "../lib/tipos";
import type { UsuarioAdmin } from "./tipos";
import { mensajeErrorCambioRol } from "./usuarios";

/** Al rol contrario: admin → usuario, usuario → admin. */
export const rolContrario = (rol: Rol): Rol => (rol === "admin" ? "usuario" : "admin");

const DETALLE: Record<Rol, string> = {
  admin: "Podrá ver el panel, las personas y los casos, y cambiar roles. Mientras sea admin, no practica.",
  usuario: "Dejará de ver el panel y las personas, y volverá a practicar con su racha y su liga.",
};

type Props = {
  usuario: UsuarioAdmin;
  guardando: boolean;
  /** Error del último intento, o null. */
  error: unknown;
  /** Quien mira es la cuenta demo de admin (para el mensaje de SIN_PERMISO). */
  esDemo: boolean;
  alConfirmar: () => void;
  alCerrar: () => void;
};

/** Confirma el cambio de rol en un <dialog> modal: Escape o «Cancelar» cierran; el foco queda adentro. */
export function DialogoCambioRol({ usuario, guardando, error, esDemo, alConfirmar, alCerrar }: Props) {
  const dialogo = useRef<HTMLDialogElement>(null);
  const { perfil } = usuario;
  const nombre = perfil.nombre ?? perfil.correo;
  const destino = rolContrario(perfil.rol);
  const hayError = error !== null && error !== undefined;
  // Reintentar solo sirve si el error es pasajero (sin conexión, límite, API caída).
  const puedeReintentar = hayError && (!(error instanceof ErrorApi) || error.reintentable);
  const mostrarConfirmar = !hayError || puedeReintentar;

  const enfocarCancelar = () => dialogo.current?.querySelector<HTMLButtonElement>("[data-cancelar]")?.focus();

  useEffect(() => {
    const elemento = dialogo.current;
    if (!elemento) return;
    // jsdom (pruebas) no tiene showModal: ahí se abre sin modal.
    if (typeof elemento.showModal === "function") {
      if (!elemento.open) elemento.showModal();
    } else {
      elemento.setAttribute("open", "");
    }
    enfocarCancelar();
    return () => {
      if (typeof elemento.close === "function" && elemento.open) elemento.close();
    };
  }, []);

  // Si el error no deja reintentar, el botón de confirmar desaparece: el foco pasa a «Cerrar».
  useEffect(() => {
    if (hayError && !puedeReintentar) enfocarCancelar();
  }, [hayError, puedeReintentar]);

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

  let textoConfirmar = `Sí, cambiar a ${destino}`;
  if (guardando) textoConfirmar = "Guardando…";
  else if (hayError) textoConfirmar = "Reintentar";

  return (
    <dialog
      ref={dialogo}
      className="dialogo-rol"
      aria-labelledby="dialogo-rol-titulo"
      aria-describedby="dialogo-rol-detalle"
      onCancel={alCancelarNativo}
      onKeyDown={alTeclear}
    >
      <h2 id="dialogo-rol-titulo">
        ¿Cambiar a {nombre} a {destino}?
      </h2>
      <p id="dialogo-rol-detalle" className="secundario">
        {DETALLE[destino]}
      </p>
      {hayError && (
        <p className="usuarios-error" role="alert">
          {mensajeErrorCambioRol(error, esDemo)}
        </p>
      )}
      <div className="dialogo-rol-acciones">
        {mostrarConfirmar && (
          <Boton onClick={alConfirmar} disabled={guardando} aria-busy={guardando}>
            {textoConfirmar}
          </Boton>
        )}
        <Boton variante="secundario" onClick={cerrarSiSePuede} disabled={guardando} data-cancelar="">
          {hayError && !puedeReintentar ? "Cerrar" : "Cancelar"}
        </Boton>
      </div>
    </dialog>
  );
}

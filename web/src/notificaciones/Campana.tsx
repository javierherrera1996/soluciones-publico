import { QueryClientContext } from "@tanstack/react-query";
import { useCallback, useContext, useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { ListaAvisos } from "./ListaAvisos";
import { useAvisos } from "./consultas";
import { textoGlobo } from "./formato";
import "./notificaciones.css";

/**
 * Campana del encabezado (los dos roles): el globo dice cuántos avisos hay sin leer y al tocarla se abre la
 * lista. El panel va en un portal para quedar encima de todo; Escape, «Cerrar» o un clic afuera lo cierran.
 */
export function Campana() {
  // Sin QueryClient no hay de dónde leer los avisos (pasa en pruebas que montan solo las rutas): no se muestra.
  return useContext(QueryClientContext) ? <CampanaConAvisos /> : null;
}

function CampanaConAvisos() {
  const { data } = useAvisos();
  const [abierta, setAbierta] = useState(false);
  const boton = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLElement>(null);
  const idPanel = useId();
  const sinLeer = data?.sin_leer ?? 0;

  const cerrar = useCallback((devolverFoco: boolean) => {
    setAbierta(false);
    if (devolverFoco) boton.current?.focus();
  }, []);

  useEffect(() => {
    if (!abierta) return;
    const alTeclear = (evento: KeyboardEvent) => {
      if (evento.key === "Escape") cerrar(true);
    };
    const alTocar = (evento: PointerEvent | MouseEvent) => {
      const objetivo = evento.target as Node | null;
      if (objetivo && !panel.current?.contains(objetivo) && !boton.current?.contains(objetivo)) cerrar(false);
    };
    document.addEventListener("keydown", alTeclear);
    document.addEventListener("mousedown", alTocar);
    return () => {
      document.removeEventListener("keydown", alTeclear);
      document.removeEventListener("mousedown", alTocar);
    };
  }, [abierta, cerrar]);

  const etiqueta = sinLeer === 0 ? "Avisos" : `Avisos: ${sinLeer} sin leer`;

  return (
    <>
      <button
        ref={boton}
        type="button"
        className="campana"
        aria-label={etiqueta}
        aria-expanded={abierta}
        aria-controls={abierta ? idPanel : undefined}
        aria-haspopup="dialog"
        onClick={() => setAbierta((a) => !a)}
      >
        <IconoCampana />
        {sinLeer > 0 && (
          <span className="campana-globo" aria-hidden="true">
            {textoGlobo(sinLeer)}
          </span>
        )}
      </button>
      {abierta &&
        createPortal(
          <ListaAvisos ref={panel} id={idPanel} alCerrar={() => cerrar(true)} alAbrirAviso={() => cerrar(false)} />,
          document.body,
        )}
    </>
  );
}

function IconoCampana() {
  return (
    <svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <path
        d="M12 3a6 6 0 0 0-6 6v3.6l-1.6 2.7A1 1 0 0 0 5.3 17h13.4a1 1 0 0 0 .9-1.7L18 12.6V9a6 6 0 0 0-6-6Z"
        fill="currentColor"
      />
      <path d="M9.5 19a2.5 2.5 0 0 0 5 0Z" fill="currentColor" />
    </svg>
  );
}

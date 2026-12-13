import { useState } from "react";
import { avisar } from "../componentes/avisos/avisos";
import "./acciones-mensaje.css";

export type Valoracion = "util" | "no_util";
const CLAVE = "confia:chat:valoraciones";

/** Una huella corta del texto (no se guarda la respuesta, solo su valoración). */
export function huella(texto: string): string {
  let h = 5381;
  for (let i = 0; i < texto.length; i++) h = ((h << 5) + h + texto.charCodeAt(i)) | 0;
  return (h >>> 0).toString(36);
}

function leerTodas(): Record<string, Valoracion> {
  try {
    return JSON.parse(localStorage.getItem(CLAVE) ?? "{}") as Record<string, Valoracion>;
  } catch {
    return {};
  }
}

export function valoracionGuardada(texto: string): Valoracion | null {
  return leerTodas()[huella(texto)] ?? null;
}

export function guardarValoracion(texto: string, valor: Valoracion | null): void {
  const todas = leerTodas();
  if (valor) todas[huella(texto)] = valor;
  else delete todas[huella(texto)];
  try {
    localStorage.setItem(CLAVE, JSON.stringify(todas));
  } catch {
    // Sin almacenamiento: la valoración vale solo en esta visita.
  }
}

/**
 * Acciones del mensaje («Message Actions»): copiar la respuesta y «¿Te sirvió?» con pulgar arriba o abajo. La
 * valoración se guarda solo en este navegador (no hay endpoint); no guarda el texto, solo una huella.
 */
export function AccionesMensaje({ texto }: { texto: string }) {
  const [copiado, setCopiado] = useState<"si" | "no" | null>(null);
  const [valor, setValor] = useState<Valoracion | null>(() => valoracionGuardada(texto));

  async function copiar() {
    try {
      await navigator.clipboard.writeText(texto);
      setCopiado("si");
    } catch {
      setCopiado("no");
    }
    window.setTimeout(() => setCopiado(null), 2500);
  }

  function valorar(nuevo: Valoracion) {
    const final = valor === nuevo ? null : nuevo;
    setValor(final);
    guardarValoracion(texto, final);
    if (final) avisar("Guardado", { detalle: "Gracias por contarnos si te sirvió." });
  }

  return (
    <div className="acciones-mensaje">
      <button type="button" className="accion-mensaje" onClick={() => void copiar()}>
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <rect x="9" y="9" width="11" height="11" rx="2" />
          <path d="M5 15V5a2 2 0 0 1 2-2h8" />
        </svg>
        {copiado === "si" ? "Copiado" : "Copiar"}
      </button>
      <div className="acciones-valorar" role="group" aria-label="¿Te sirvió?">
        <span className="acciones-pregunta" aria-hidden="true">
          ¿Te sirvió?
        </span>
        <button type="button" className="accion-mensaje accion-pulgar" aria-pressed={valor === "util"} aria-label="Sí, me sirvió" onClick={() => valorar("util")}>
          <svg viewBox="0 0 24 24" width="18" height="18" fill={valor === "util" ? "currentColor" : "none"} stroke="currentColor" strokeWidth="2" strokeLinejoin="round" aria-hidden="true">
            <path d="M7 11v9H4v-9h3Zm0 0 4-8a2 2 0 0 1 2 2v4h5.5a2 2 0 0 1 2 2.3l-1.2 7A2 2 0 0 1 17.3 20H7" />
          </svg>
        </button>
        <button type="button" className="accion-mensaje accion-pulgar" aria-pressed={valor === "no_util"} aria-label="No me sirvió" onClick={() => valorar("no_util")}>
          <svg viewBox="0 0 24 24" width="18" height="18" fill={valor === "no_util" ? "currentColor" : "none"} stroke="currentColor" strokeWidth="2" strokeLinejoin="round" aria-hidden="true" style={{ transform: "rotate(180deg)" }}>
            <path d="M7 11v9H4v-9h3Zm0 0 4-8a2 2 0 0 1 2 2v4h5.5a2 2 0 0 1 2 2.3l-1.2 7A2 2 0 0 1 17.3 20H7" />
          </svg>
        </button>
      </div>
      <p className="acciones-estado" role="status">
        {copiado === "si" ? "Respuesta copiada." : copiado === "no" ? "No se pudo copiar. Selecciona el texto y cópialo." : ""}
      </p>
    </div>
  );
}

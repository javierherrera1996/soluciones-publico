// Invitación a practicar al abrir la app (D17). Es el instrumento de la evaluación de impacto: su texto es neutro
// (solo invita a practicar) y no recuerda el estudio, la medición ni los juegos de confianza. A quien le tocó en el
// sorteo le sale como mucho una vez al día (lo decide la API) y aquí, además, una sola vez por pestaña. Solo sale en
// «Hoy» (/sesion?vista=resumen, SPEC §15.5): nunca sobre el chat, Progreso, Perfil, un juego, /confianza ni el consentimiento. Se registra por separado: mostrada (popup/visto), respuesta
// (popup/respuesta) e inicio (la pantalla /sesion?origen=popup_random llama POST /v1/practica/inicio).
import { QueryClientContext } from "@tanstack/react-query";
import { useContext, useEffect, useMemo, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router";
import { Boton } from "../componentes/Boton";
import { useSesion } from "../sesion/sesion";
import { useMarcarPopupVisto, usePopup, useResponderPopup } from "./consultas";
import "./confianza.css";

export const RUTA_POPUP = "/sesion?origen=popup_random";
const CLAVE = "cuidadores-play:invitacion-practica";

function yaSalio(id: string): boolean {
  try {
    return window.sessionStorage.getItem(CLAVE) === id;
  } catch {
    return false;
  }
}

function marcar(id: string) {
  try {
    window.sessionStorage.setItem(CLAVE, id);
  } catch {
    // Sin sessionStorage (modo privado estricto): la API igual limita a una vez al día.
  }
}

export function InvitacionPractica() {
  // Sin QueryClient (pruebas que montan solo las rutas) no hay a quién preguntar: no se muestra.
  return useContext(QueryClientContext) ? <Invitacion /> : null;
}

function Invitacion() {
  const { perfil } = useSesion();
  const { pathname, search } = useLocation();
  const navegar = useNavigate();
  const id = perfil?.id ?? "";
  // Se lee una vez por persona: al marcarla abajo no se vuelve a leer, así la invitación abierta no se cierra sola.
  const salioAntes = useMemo(() => (id ? yaSalio(id) : true), [id]);
  const fueraDeLugar = !(pathname === "/sesion" && new URLSearchParams(search).get("vista") === "resumen");
  const popup = usePopup(perfil?.rol === "usuario" && !salioAntes && !fueraDeLugar);
  const visto = useMarcarPopupVisto();
  const responder = useResponderPopup();
  const [abierta, setAbierta] = useState(false);
  const dialogo = useRef<HTMLDivElement>(null);
  const lanzada = useRef(false);

  const mostrar = popup.data?.mostrar === true;
  useEffect(() => {
    if (!mostrar || salioAntes || fueraDeLugar || !id || lanzada.current) return;
    lanzada.current = true;
    marcar(id);
    setAbierta(true);
    visto.mutate();
    // Solo cuando llega la respuesta: `visto` cambia en cada render.
  }, [mostrar, salioAntes, fueraDeLugar, id]);

  const cerrar = (acepto: boolean) => {
    setAbierta(false);
    responder.mutate(acepto);
    if (acepto) navegar(RUTA_POPUP);
  };

  useEffect(() => {
    if (!abierta) return;
    dialogo.current?.querySelector<HTMLButtonElement>("button")?.focus();
    const alTeclear = (e: KeyboardEvent) => e.key === "Escape" && cerrar(false);
    window.addEventListener("keydown", alTeclear);
    return () => window.removeEventListener("keydown", alTeclear);
    // `cerrar` cambia en cada render; basta con registrar la tecla al abrir.
  }, [abierta]);

  if (!abierta) return null;
  return (
    <div className="invitacion-fondo" onClick={(e) => e.target === e.currentTarget && cerrar(false)}>
      <div ref={dialogo} className="invitacion tarjeta" role="dialog" aria-modal="true" aria-labelledby="invitacion-titulo">
        <div className="invitacion-reloj" aria-hidden="true">
          <span>5</span>
          <small>min</small>
        </div>
        <h2 id="invitacion-titulo">¿Practicamos 5 minutos ahora?</h2>
        <div className="invitacion-acciones">
          <Boton onClick={() => cerrar(true)}>Sí, vamos</Boton>
          <Boton variante="secundario" onClick={() => cerrar(false)}>
            Ahora no
          </Boton>
        </div>
      </div>
    </div>
  );
}

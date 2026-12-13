// Reel del día: cerrado es una fila pequeña; se abre y se reproduce solo cuando la persona lo pide.
import { useContext, useEffect, useRef, useState } from "react";
import { ContextoSesion } from "../sesion/sesion";
import { useSonido } from "../sonidos/sonidos";
import { elegirReel, leerCatalogo, pDominioDesde, type Reel } from "./reels";
import "./reels.css";

export const CATALOGO_REELS = "/reels/reels.json";
const NO_DISPONIBLE = "El reel de hoy no está disponible en este momento. Sigue con tu práctica: no te pierdes nada.";

type Estado = { fase: "cargando" } | { fase: "listo"; reel: Reel } | { fase: "sin_reel" };

export function ReelDelDia({ habilidad }: { habilidad?: string | null }) {
  const sesion = useContext(ContextoSesion);
  const api = sesion?.perfil ? sesion.api : null;
  const [estado, setEstado] = useState<Estado>({ fase: "cargando" });
  const [abierto, setAbierto] = useState(false);
  const [fallo, setFallo] = useState(false);
  const video = useRef<HTMLVideoElement>(null);
  useSonido(estado.fase === "listo" && "notificacion");

  useEffect(() => {
    let vigente = true;
    (async () => {
      try {
        const r = await fetch(CATALOGO_REELS);
        if (!r.ok) throw new Error(String(r.status));
        const reels = leerCatalogo(await r.json());
        let pDominio: Record<string, number> | null = null;
        if (reels.length > 1 && api) {
          try {
            pDominio = pDominioDesde(await api.get<unknown>("/v1/yo/dominio"));
          } catch {
            // Sin dominio se elige por la habilidad que se practica ahora.
          }
        }
        const reel = elegirReel(reels, pDominio, habilidad);
        if (vigente) setEstado(reel ? { fase: "listo", reel } : { fase: "sin_reel" });
      } catch {
        if (vigente) setEstado({ fase: "sin_reel" });
      }
    })();
    return () => {
      vigente = false;
    };
  }, [api, habilidad]);

  // Subtítulos encendidos por defecto, también en navegadores que ignoran `default` en la pista.
  function mostrarSubtitulos() {
    const pistas = video.current?.textTracks;
    if (!pistas) return;
    for (let i = 0; i < pistas.length; i++) pistas[i].mode = i === 0 ? "showing" : "disabled";
  }

  function abrir() {
    setFallo(false);
    setAbierto(true);
  }

  // La persona pidió verlo: se intenta reproducir. Si el navegador no deja, quedan los controles.
  useEffect(() => {
    if (!abierto || !video.current) return;
    mostrarSubtitulos();
    try {
      const p = video.current.play();
      if (p && typeof p.catch === "function") p.catch(() => {});
    } catch {
      // jsdom y algunos navegadores no reproducen sin más: no importa.
    }
  }, [abierto]);

  if (estado.fase === "cargando") return null;
  if (estado.fase === "sin_reel" || fallo) {
    return (
      <p className="reel-dia-aviso" role="status">
        {NO_DISPONIBLE}
      </p>
    );
  }

  const { reel } = estado;
  if (!abierto) {
    return (
      <button type="button" className="reel-dia-abrir" onClick={abrir}>
        {reel.poster && <img src={reel.poster} alt="" className="reel-dia-mini" width={36} height={64} loading="lazy" />}
        <span className="reel-dia-texto">
          <strong>Ver el reel del día ({Math.round(reel.duracion_s)} s)</strong>
          <span>{reel.titulo}</span>
        </span>
        <span aria-hidden="true" className="reel-dia-play">▶</span>
      </button>
    );
  }

  const paginas = [...new Set(reel.citas.map((c) => c.pagina))].sort((a, b) => a - b);
  return (
    <figure className="reel-dia" aria-label={`Reel del día: ${reel.titulo}`}>
      <video
        ref={video}
        className="reel-dia-video"
        controls
        playsInline
        preload="metadata"
        poster={reel.poster ?? undefined}
        src={reel.video}
        onLoadedMetadata={mostrarSubtitulos}
        onError={() => setFallo(true)}
      >
        <track kind="captions" src={reel.subtitulos} srcLang="es" label="Español" default />
      </video>
      <figcaption>
        <strong>{reel.titulo}</strong>
        {paginas.length > 0 && (
          <span>
            {reel.tema_nombre ? `${reel.tema_nombre} · ` : ""}Manual, p. {paginas.join(", ")}
          </span>
        )}
        <span className="reel-dia-credito">Animación y voz generadas con IA. Sin personas reales.</span>
      </figcaption>
      <button type="button" className="reel-dia-cerrar" onClick={() => setAbierto(false)}>
        Cerrar el reel
      </button>
    </figure>
  );
}

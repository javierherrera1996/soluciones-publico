import { useEffect, useLayoutEffect, useState, type CSSProperties } from "react";
import { Boton } from "../componentes/Boton";
import { useSonido } from "../sonidos/sonidos";
import type { GamificacionEstado } from "./tipos";
import "./gamificacion.css";

/** Lo último que la persona vio del hábito (se guarda por persona en este navegador). */
export type Foto = { xp_total: number; nivel: number; racha: number; meta_cumplida: boolean; dia: string };

export type Novedades = { xp: number; rachaSube: boolean; metaCumplida: boolean; nivelNuevo: number | null };

const SIN_NOVEDADES: Novedades = { xp: 0, rachaSube: false, metaCumplida: false, nivelNuevo: null };

export function fotoDe(e: GamificacionEstado, dia: string): Foto {
  return { xp_total: e.xp_total, nivel: e.nivel.numero, racha: e.racha.dias, meta_cumplida: e.meta_diaria.cumplida, dia };
}

/** Qué celebrar entre lo que la persona vio y lo que hay ahora. Sin foto previa (primera vez) no se celebra nada. */
export function novedades(previa: Foto | null, actual: Foto): Novedades {
  if (!previa) return SIN_NOVEDADES;
  return {
    xp: Math.max(actual.xp_total - previa.xp_total, 0),
    rachaSube: actual.racha > previa.racha,
    metaCumplida: actual.meta_cumplida && !(previa.meta_cumplida && previa.dia === actual.dia),
    nivelNuevo: actual.nivel > previa.nivel ? actual.nivel : null,
  };
}

export function hayNovedades(n: Novedades): boolean {
  return n.xp > 0 || n.rachaSube || n.metaCumplida || n.nivelNuevo !== null;
}

/** Fecha de hoy en Bogotá (AAAA-MM-DD), la misma zona con que la API cuenta los días. */
export function hoyEnBogota(ahora = new Date()): string {
  return ahora.toLocaleDateString("en-CA", { timeZone: "America/Bogota" });
}

const DURACION_XP_MS = 1300;

/** «+N XP» sale del centro y vuela al contador de la cabecera ([data-marcador-xp] visible). */
export function CelebracionXP({ cantidad, alTerminar }: { cantidad: number; alTerminar: () => void }) {
  const [destino, setDestino] = useState<CSSProperties>({});
  useSonido("xp");

  useLayoutEffect(() => {
    const visibles = [...document.querySelectorAll<HTMLElement>("[data-marcador-xp]")]
      .map((el) => el.getBoundingClientRect())
      .filter((r) => r.width > 0);
    const r = visibles[0];
    if (!r) return;
    const dx = r.left + r.width / 2 - window.innerWidth / 2;
    const dy = r.top + r.height / 2 - window.innerHeight * 0.55;
    setDestino({ "--dx": `${Math.round(dx)}px`, "--dy": `${Math.round(dy)}px` } as CSSProperties);
  }, []);

  useEffect(() => {
    const reloj = window.setTimeout(alTerminar, DURACION_XP_MS + 200); // por si el navegador no avisa el fin
    return () => window.clearTimeout(reloj);
  }, [alTerminar]);

  return (
    <div className="xp-vuela" style={destino} onAnimationEnd={alTerminar} role="status">
      +{cantidad} XP
    </div>
  );
}

const COLORES = ["var(--verde)", "var(--azul)", "var(--naranja)", "var(--rojo)", "var(--morado)", "var(--acento)"];

/** Confeti de la meta diaria: 36 papelitos con CSS. Con movimiento reducido, no sale. */
export function Confeti({ alTerminar }: { alTerminar: () => void }) {
  useEffect(() => {
    const reloj = window.setTimeout(alTerminar, 3200);
    return () => window.clearTimeout(reloj);
  }, [alTerminar]);
  return (
    <div className="confeti" aria-hidden="true">
      {Array.from({ length: 36 }, (_, i) => {
        const estilo = {
          left: `${(i * 37) % 100}%`,
          background: COLORES[i % COLORES.length],
          "--espera": `${(i % 9) * 0.07}s`,
          "--dur": `${1.8 + ((i * 13) % 10) / 10}s`,
          "--deriva": `${((i * 29) % 120) - 60}px`,
          "--giro": `${360 + ((i * 47) % 360)}deg`,
        } as CSSProperties;
        return <span key={i} style={estilo} />;
      })}
    </div>
  );
}

type PropsAviso = { tipo: "meta" | "nivel"; nivel?: number; alCerrar: () => void };

/** Aviso abajo de la pantalla: meta cumplida o subida de nivel. Se cierra solo a los 6 segundos. */
export function AvisoCelebracion({ tipo, nivel, alCerrar }: PropsAviso) {
  useSonido(tipo === "nivel" ? "subir_nivel" : "meta_cumplida");
  useEffect(() => {
    const reloj = window.setTimeout(alCerrar, 6000);
    return () => window.clearTimeout(reloj);
  }, [alCerrar]);
  return (
    <div className={tipo === "nivel" ? "aviso-celebracion aviso-nivel" : "aviso-celebracion"} role="status">
      {tipo === "nivel" ? (
        <span className="insignia-nivel" aria-hidden="true">
          {nivel}
        </span>
      ) : (
        <span className="insignia-nivel" style={{ background: "var(--verde)", borderColor: "var(--verde-borde)" }} aria-hidden="true">
          ✓
        </span>
      )}
      <div>
        <strong>{tipo === "nivel" ? `¡Subiste al nivel ${nivel}!` : "¡Meta de hoy cumplida!"}</strong>
        <p>{tipo === "nivel" ? "Tu práctica se nota." : "Hiciste los tres momentos de la sesión."}</p>
      </div>
      <Boton variante="secundario" onClick={alCerrar} aria-label="Cerrar aviso">
        Listo
      </Boton>
    </div>
  );
}

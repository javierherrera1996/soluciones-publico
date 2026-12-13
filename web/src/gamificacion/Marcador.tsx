import { QueryClientContext, useQueryClient } from "@tanstack/react-query";
import { useCallback, useContext, useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router";
import { clases } from "../componentes/clases";
import { useSesion } from "../sesion/sesion";
import { useSonido } from "../sonidos/sonidos";
import { avisar } from "../componentes/avisos/avisos";
import { AvisoCelebracion, CelebracionXP, Confeti, fotoDe, hoyEnBogota, novedades, type Foto, type Novedades } from "./Celebraciones";
import { clavesGamificacion, useGamificacion } from "./consultas";
import { EncuestaSatisfaccion } from "./Encuesta";
import { AnilloMeta } from "./MetaDiaria";
import { Racha } from "./Racha";
import "./gamificacion.css";

const clave = (usuarioId: string) => `cuidadores-play:habito:${usuarioId}`;

function leerFoto(usuarioId: string): Foto | null {
  try {
    const texto = window.localStorage.getItem(clave(usuarioId));
    return texto ? (JSON.parse(texto) as Foto) : null;
  } catch {
    return null;
  }
}

function guardarFoto(usuarioId: string, foto: Foto) {
  try {
    window.localStorage.setItem(clave(usuarioId), JSON.stringify(foto));
  } catch {
    // Sin almacenamiento (modo privado): no se celebra entre visitas, nada más.
  }
}

/** Devuelve true un momento cuando `valor` sube respecto al render anterior (para animar el marcador). */
function useSubio(valor: number | undefined): boolean {
  const previo = useRef(valor);
  const [subio, setSubio] = useState(false);
  useEffect(() => {
    if (valor !== undefined && previo.current !== undefined && valor > previo.current) {
      setSubio(true);
      const reloj = window.setTimeout(() => setSubio(false), 1300);
      previo.current = valor;
      return () => window.clearTimeout(reloj);
    }
    previo.current = valor;
    return undefined;
  }, [valor]);
  return subio;
}

/**
 * Racha, XP, nivel y meta de hoy en la cabecera del usuario (HAC-39). Lleva a /liga.
 * `variante="lateral"`: tarjeta de la barra lateral (768 px o más). `"cabecera"`: fila corta del celular.
 */
export function MarcadorJuego(props: { variante: "lateral" | "cabecera" }) {
  // Sin React Query (algunas pruebas del marco) no hay marcador.
  return useContext(QueryClientContext) ? <Marcador {...props} /> : null;
}

function Marcador({ variante }: { variante: "lateral" | "cabecera" }) {
  const { data: estado } = useGamificacion();
  const rachaSube = useSubio(estado?.racha.dias);
  useSonido(rachaSube && "racha");
  const xpSube = useSubio(estado?.xp_total);
  if (!estado) return null;
  const { racha, nivel, meta_diaria: meta } = estado;
  const descripcion =
    `Racha de ${racha.dias} ${racha.dias === 1 ? "día" : "días"}, ${estado.xp_total} XP, nivel ${nivel.numero}, ` +
    `meta de hoy ${meta.hechos} de ${meta.total}. Ver la liga`;
  const xp = (
    <span className={clases("marcador-xp", xpSube && "marcador-xp-sube")} data-marcador-xp="">
      {estado.xp_total}
      <small>XP</small>
    </span>
  );

  if (variante === "cabecera") {
    return (
      <Link to="/liga" className="marcador marcador-cabecera" aria-label={descripcion}>
        <Racha dias={racha.dias} practicoHoy={racha.practico_hoy} crece={rachaSube} />
        {xp}
      </Link>
    );
  }
  // Hacia abajo y con un hueco visible mientras falte XP: 149 de 150 no debe parecer un nivel completo.
  const proporcion = (estado.xp_total - nivel.xp_desde) / Math.max(nivel.xp_hasta - nivel.xp_desde, 1);
  const avanceNivel = estado.xp_total >= nivel.xp_hasta ? 100 : Math.min(94, Math.floor(proporcion * 100));
  // Tres columnas (racha, XP y meta de hoy, con el rótulo bajo el número) y debajo el nivel a todo el ancho.
  // Los rótulos se quedan en texto pequeño y la descripción completa va en aria-label y en title.
  return (
    <Link to="/liga" className="marcador marcador-lateral" aria-label={descripcion} title={descripcion}>
      <span className="marcador-fila">
        <span className="marcador-dato">
          <Racha dias={racha.dias} practicoHoy={racha.practico_hoy} crece={rachaSube} />
          <small className="marcador-rotulo">{racha.dias === 1 ? "día" : "días"}</small>
        </span>
        <span className="marcador-dato">{xp}</span>
        <span className="marcador-dato">
          <AnilloMeta meta={meta} lado={30} />
          <small className="marcador-rotulo">hoy</small>
        </span>
      </span>
      <span className="marcador-nivel">
        <span className="marcador-nivel-nombre">Nivel {nivel.numero}</span>
        <span className="barra-nivel" aria-hidden="true">
          <span style={{ width: `${avanceNivel}%` }} />
        </span>
        <span className="marcador-nivel-cifra">
          {estado.xp_total} de {nivel.xp_hasta} XP
        </span>
      </span>
    </Link>
  );
}

/**
 * Celebraciones del hábito, una sola vez por pantalla: XP que vuela al contador, confeti al cumplir la meta y aviso
 * de nivel nuevo. Compara con lo último que la persona vio en este navegador. Vuelve a pedir el estado al cambiar de
 * pantalla (al volver de un juego, por ejemplo).
 */
export function CelebracionesJuego() {
  return useContext(QueryClientContext) ? <Celebraciones /> : null;
}

function Celebraciones() {
  const { perfil } = useSesion();
  const usuarioId = perfil?.id ?? null;
  const { data: estado } = useGamificacion();
  const clienteQuery = useQueryClient();
  const { pathname } = useLocation();
  const primera = useRef(true);
  const [actual, setActual] = useState<Novedades | null>(null);

  useEffect(() => {
    if (primera.current) {
      primera.current = false;
      return;
    }
    void clienteQuery.invalidateQueries({ queryKey: clavesGamificacion.estado(usuarioId) });
  }, [pathname, clienteQuery, usuarioId]);

  useEffect(() => {
    if (!estado || !usuarioId) return;
    const foto = fotoDe(estado, hoyEnBogota());
    const nuevas = novedades(leerFoto(usuarioId), foto);
    guardarFoto(usuarioId, foto);
    if (nuevas.xp > 0 || nuevas.metaCumplida || nuevas.nivelNuevo !== null) setActual(nuevas);
  }, [estado, usuarioId]);

  // Con «reducir movimiento», el «+N XP» que vuela casi no se ve: también sale como aviso breve (sin otro sonido).
  const xpNueva = actual?.xp ?? 0;
  useEffect(() => {
    if (xpNueva > 0 && typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      avisar(`+${xpNueva} XP`, { tono: "logro" });
    }
  }, [xpNueva]);

  const sinXP = useCallback(() => setActual((a) => (a ? { ...a, xp: 0 } : a)), []);
  const sinMeta = useCallback(() => setActual((a) => (a ? { ...a, metaCumplida: false } : a)), []);
  const sinNivel = useCallback(() => setActual((a) => (a ? { ...a, nivelNuevo: null, metaCumplida: false } : a)), []);

  // La encuesta de satisfacción sale flotando en /sesion cuando la sesión de hoy quedó completa (si toca), después
  // de las celebraciones. También está fija en /liga.
  const encuesta =
    pathname === "/sesion" && estado?.meta_diaria.cumplida === true && !actual?.nivelNuevo && !actual?.metaCumplida;
  if (!actual) return encuesta ? <EncuestaSatisfaccion flotante /> : null;
  return (
    <>
      {encuesta && <EncuestaSatisfaccion flotante />}
      {actual.xp > 0 && <CelebracionXP key={`xp-${estado?.xp_total}`} cantidad={actual.xp} alTerminar={sinXP} />}
      {actual.metaCumplida && <Confeti alTerminar={() => undefined} />}
      {actual.nivelNuevo !== null ? (
        <AvisoCelebracion tipo="nivel" nivel={actual.nivelNuevo} alCerrar={sinNivel} />
      ) : (
        actual.metaCumplida && <AvisoCelebracion tipo="meta" alCerrar={sinMeta} />
      )}
    </>
  );
}

/**
 * Sonidos de la app. Reglas:
 * - `reproducir(nombre)` nunca rompe: si el archivo no carga o el navegador no deja, se ignora en silencio.
 * - Nada suena antes del primer gesto de la persona (políticas de autoplay); `iniciarSonidos()` lo escucha.
 * - Preferencia «Sonidos: sí/no» en localStorage; activados por defecto.
 * - Precarga perezosa: los archivos se piden después del primer gesto, no al abrir la app.
 * - Nunca suena dos veces el mismo sonido a la vez.
 * Usa Web Audio si existe (más fiable en iPhone después de respuestas de la API) y, si no, `new Audio`.
 */
import { useEffect } from "react";
import { CATALOGO, NOMBRES_SONIDO, urlSonido, type NombreSonido } from "./catalogo";

export type { NombreSonido } from "./catalogo";

export const CLAVE_SONIDOS = "cuidadores-sonidos";
/** Si un archivo tarda más que esto en cargar, ya no suena: llegaría tarde para el momento. */
const ESPERA_MAXIMA_MS = 1500;
/** Por si el navegador nunca avisa el final: libera el sonido para la próxima vez. */
const LIBERAR_MS = 4000;

type Reproduccion = { detener: () => void };
type Motor = {
  desbloquear: () => void;
  precargar: (nombre: NombreSonido) => void;
  tocar: (nombre: NombreSonido, volumen: number, alTerminar: () => void) => Reproduccion;
};

let motorActual: Motor | null | undefined;
let huboGesto = false;
let iniciado = false;
let precargado = false;
const sonando = new Map<NombreSonido, () => void>();
const rotos = new Set<NombreSonido>();
let celebracion: { nombre: NombreSonido; prioridad: number } | null = null;

export function sonidosActivados(): boolean {
  try {
    return localStorage.getItem(CLAVE_SONIDOS) !== "no";
  } catch {
    return true;
  }
}

export function guardarSonidos(activados: boolean): void {
  try {
    if (activados) localStorage.removeItem(CLAVE_SONIDOS);
    else localStorage.setItem(CLAVE_SONIDOS, "no");
  } catch {
    // Sin almacenamiento: vale para esta visita.
  }
  if (activados) precargarTodo();
  else for (const detener of [...sonando.values()]) detener();
}

function crearMotorWebAudio(Contexto: typeof AudioContext): Motor {
  let ctx: AudioContext | null = null;
  const buffers = new Map<NombreSonido, Promise<AudioBuffer | null>>();
  const contexto = (): AudioContext => {
    ctx ??= new Contexto();
    if (ctx.state === "suspended") void ctx.resume().catch(() => undefined);
    return ctx;
  };
  const cargar = (nombre: NombreSonido): Promise<AudioBuffer | null> => {
    let promesa = buffers.get(nombre);
    if (!promesa) {
      promesa = fetch(urlSonido(nombre))
        .then((r) => {
          if (!r.ok) throw new Error(String(r.status));
          return r.arrayBuffer();
        })
        .then((datos) => new Promise<AudioBuffer>((ok, mal) => void contexto().decodeAudioData(datos, ok, mal)))
        .catch(() => {
          rotos.add(nombre);
          return null;
        });
      buffers.set(nombre, promesa);
    }
    return promesa;
  };
  return {
    desbloquear: () => void contexto(),
    precargar: (nombre) => void cargar(nombre),
    tocar(nombre, volumen, alTerminar) {
      const pedido = Date.now();
      let fuente: AudioBufferSourceNode | null = null;
      let cancelado = false;
      cargar(nombre)
        .then((buffer) => {
          if (!buffer || cancelado || Date.now() - pedido > ESPERA_MAXIMA_MS) return alTerminar();
          const c = contexto();
          const ganancia = c.createGain();
          ganancia.gain.value = volumen;
          fuente = c.createBufferSource();
          fuente.buffer = buffer;
          fuente.connect(ganancia).connect(c.destination);
          fuente.onended = alTerminar;
          fuente.start();
        })
        .catch(alTerminar);
      return {
        detener() {
          cancelado = true;
          try {
            fuente?.stop();
          } catch {
            // Ya había terminado.
          }
          alTerminar();
        },
      };
    },
  };
}

function crearMotorHtml(): Motor {
  const audios = new Map<NombreSonido, HTMLAudioElement>();
  const audio = (nombre: NombreSonido): HTMLAudioElement => {
    let a = audios.get(nombre);
    if (!a) {
      a = new Audio(urlSonido(nombre));
      a.preload = "auto";
      a.addEventListener("error", () => rotos.add(nombre));
      audios.set(nombre, a);
    }
    return a;
  };
  return {
    desbloquear: () => undefined,
    precargar: (nombre) => void audio(nombre),
    tocar(nombre, volumen, alTerminar) {
      const a = audio(nombre);
      a.volume = volumen;
      try {
        a.currentTime = 0;
      } catch {
        // Aún sin datos: empieza desde el principio de todos modos.
      }
      a.onended = alTerminar;
      const promesa = a.play() as Promise<void> | undefined;
      if (promesa && typeof promesa.catch === "function") promesa.catch(alTerminar);
      return {
        detener() {
          try {
            a.pause();
          } catch {
            // Nada que detener.
          }
          alTerminar();
        },
      };
    },
  };
}

function motor(): Motor | null {
  if (motorActual !== undefined) return motorActual;
  try {
    const ventana = window as typeof window & { webkitAudioContext?: typeof AudioContext };
    const Contexto = ventana.AudioContext ?? ventana.webkitAudioContext;
    if (Contexto) motorActual = crearMotorWebAudio(Contexto);
    else if (typeof Audio !== "undefined") motorActual = crearMotorHtml();
    else motorActual = null;
  } catch {
    motorActual = null;
  }
  return motorActual;
}

function precargarTodo(): void {
  if (precargado || !huboGesto || !sonidosActivados()) return;
  const m = motor();
  if (!m) return;
  precargado = true;
  for (const nombre of NOMBRES_SONIDO) {
    try {
      m.precargar(nombre);
    } catch {
      rotos.add(nombre);
    }
  }
}

/** Suena `nombre` si se puede. Nunca lanza errores. */
export function reproducir(nombre: NombreSonido): void {
  try {
    const def = CATALOGO[nombre];
    if (!def || !huboGesto || !sonidosActivados() || rotos.has(nombre) || sonando.has(nombre)) return;
    const m = motor();
    if (!m) return;
    if (def.prioridad !== undefined) {
      if (celebracion && celebracion.prioridad >= def.prioridad) return;
      if (celebracion) sonando.get(celebracion.nombre)?.();
      celebracion = { nombre, prioridad: def.prioridad };
    }
    let terminado = false;
    let reloj: ReturnType<typeof setTimeout> | undefined;
    const alTerminar = () => {
      if (terminado) return;
      terminado = true;
      if (reloj !== undefined) clearTimeout(reloj);
      sonando.delete(nombre);
      if (celebracion?.nombre === nombre) celebracion = null;
    };
    sonando.set(nombre, alTerminar);
    reloj = setTimeout(alTerminar, LIBERAR_MS);
    const reproduccion = m.tocar(nombre, def.volumen, alTerminar);
    if (!terminado) sonando.set(nombre, reproduccion.detener);
  } catch {
    // Un sonido nunca rompe la app.
  }
}

/** Suena `nombre` al montar el componente y cada vez que cambie (o cambie `clave`). Con null o false no suena. */
export function useSonido(nombre: NombreSonido | null | false | undefined, clave?: unknown): void {
  useEffect(() => {
    if (nombre) reproducir(nombre);
  }, [nombre, clave]);
}

/** Resultado de la conversación o de Tradúcelo: acierto si la mitad o más de los criterios salieron bien. */
export function sonidoDeCalificacion(c: { aciertos: number; total: number; intento_manipulacion?: boolean }): NombreSonido | null {
  if (c.total <= 0) return null;
  return !c.intento_manipulacion && c.aciertos * 2 >= c.total ? "acierto" : "error";
}

function alGesto(evento: Event): void {
  if (evento.type === "keydown" && (evento as KeyboardEvent).key === "Escape") return;
  huboGesto = true;
  try {
    motor()?.desbloquear();
  } catch {
    // Sin audio en este navegador.
  }
  precargarTodo();
}

function alClic(evento: Event): void {
  const objetivo = evento.target as Element | null;
  const boton = typeof objetivo?.closest === "function" ? objetivo.closest(".boton-principal") : null;
  if (boton && !(boton as HTMLButtonElement).disabled) reproducir("toque");
}

/** Escucha el primer gesto de la persona y el toque de los botones principales. Se llama una vez en main.tsx. */
export function iniciarSonidos(): void {
  if (iniciado || typeof document === "undefined") return;
  iniciado = true;
  for (const tipo of ["pointerdown", "keydown", "touchend", "click"]) {
    document.addEventListener(tipo, alGesto, { capture: true, passive: true });
  }
  document.addEventListener("click", alClic, { capture: true, passive: true });
}

/** Solo para pruebas: vuelve al estado inicial (sin gesto, sin motor y sin listeners). */
export function reiniciarSonidosParaPruebas(): void {
  for (const tipo of ["pointerdown", "keydown", "touchend", "click"]) {
    document.removeEventListener(tipo, alGesto, { capture: true });
  }
  document.removeEventListener("click", alClic, { capture: true });
  motorActual = undefined;
  huboGesto = false;
  iniciado = false;
  precargado = false;
  sonando.clear();
  rotos.clear();
  celebracion = null;
}

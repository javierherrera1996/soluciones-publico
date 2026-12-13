import { useEffect, useRef, useState } from "react";

export function EscenaSonora({ archivo, transcripcion }: { archivo?: string; transcripcion: string }) {
  const voz = useRef<SpeechSynthesisUtterance | null>(null);
  const [leyendo, setLeyendo] = useState(false);
  const [fallo, setFallo] = useState(false);
  const puedeLeer = typeof window !== "undefined"
    && typeof window.speechSynthesis?.speak === "function"
    && typeof window.SpeechSynthesisUtterance === "function";

  function detener() {
    if (!voz.current) return;
    voz.current.onend = null;
    voz.current.onerror = null;
    voz.current = null;
    window.speechSynthesis.cancel();
  }

  useEffect(() => detener, []);

  function escuchar() {
    if (leyendo) {
      detener();
      setLeyendo(false);
      return;
    }

    const narracion = new SpeechSynthesisUtterance(transcripcion);
    narracion.lang = "es-CO";
    const voces = window.speechSynthesis.getVoices();
    narracion.voice = voces.find((v) => v.localService && v.lang === "es-CO")
      ?? voces.find((v) => v.localService && /^es(?:-|_)/i.test(v.lang))
      ?? null;
    narracion.onend = () => {
      voz.current = null;
      setLeyendo(false);
    };
    narracion.onerror = () => {
      voz.current = null;
      setLeyendo(false);
      setFallo(true);
    };
    voz.current = narracion;
    setLeyendo(true);
    setFallo(false);
    window.speechSynthesis.speak(narracion);
  }

  return (
    <div className="escucha-audio">
      {archivo ? (
        <audio controls preload="none" src={`/escucha/${archivo}.mp3`} aria-label="Escuchar la escena" />
      ) : puedeLeer && (
        <button type="button" className="boton boton-secundario escucha-reproducir" onClick={escuchar}>
          {leyendo ? "Detener lectura" : "Escuchar reacción"}
        </button>
      )}
      {fallo && <p role="status">El dispositivo no pudo leer la reacción. Puedes leerla abajo.</p>}
      <details open={archivo ? undefined : true}>
        <summary>Leer transcripción</summary>
        <p>{transcripcion}</p>
      </details>
    </div>
  );
}

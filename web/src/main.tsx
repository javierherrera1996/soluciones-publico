import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { iniciarTema } from "./componentes/tema";
import { registrarServiceWorker } from "./notificaciones/push";
import { iniciarSonidos } from "./sonidos/sonidos";
import "./estilos.css";

iniciarTema();
iniciarSonidos();

/**
 * En modo mocks, MSW debe estar listo antes de la primera llamada a la API.
 * Se lee import.meta.env directo para que el build sin mocks no incluya MSW.
 */
async function prepararMocks() {
  if (import.meta.env.VITE_USE_MOCKS !== "true") return;
  try {
    const { iniciarMocks } = await import("../mocks/navegador");
    await iniciarMocks();
  } catch (error) {
    console.error("No se pudo iniciar el servidor falso (MSW).", error);
  }
}

void prepararMocks().then(() => {
  createRoot(document.getElementById("root")!).render(
    <StrictMode>
      <App />
    </StrictMode>,
  );
});

// Avisos push y app instalable (HAC-26, HAC-40). Con mocks no: MSW usa su propio service worker en el mismo alcance.
if (import.meta.env.VITE_USE_MOCKS !== "true") registrarServiceWorker();

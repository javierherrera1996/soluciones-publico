import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./estilos.css";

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

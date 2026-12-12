import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig, searchForWorkspaceRoot } from "vite";

// En las vistas previas de Vercel el servidor falso queda prendido mientras la API no esté lista.
// Para apagarlo, define VITE_USE_MOCKS=false en las variables de Preview del proyecto cuidadores-play.
if (process.env.VERCEL_ENV === "preview" && process.env.VITE_USE_MOCKS === undefined) {
  process.env.VITE_USE_MOCKS = "true";
}

export default defineConfig({
  plugins: [react()],
  server: {
    fs: {
      // mocks/ importa los ejemplos de ../contratos/ejemplos/.
      allow: [searchForWorkspaceRoot(process.cwd()), fileURLToPath(new URL("../contratos", import.meta.url))],
    },
  },
});

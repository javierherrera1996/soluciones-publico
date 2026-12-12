import { setupWorker } from "msw/browser";
import { manejadores } from "./manejadores";

/** Arranca MSW en el navegador. El worker está en public/mockServiceWorker.js (npx msw init public). */
export async function iniciarMocks(): Promise<void> {
  const worker = setupWorker(...manejadores);
  await worker.start({
    onUnhandledFrame: "bypass",
    serviceWorker: { url: `${import.meta.env.BASE_URL}mockServiceWorker.js` },
  });
}

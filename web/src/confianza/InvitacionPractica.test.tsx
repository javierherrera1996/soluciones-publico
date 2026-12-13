// @vitest-environment jsdom
// Pop-up aleatorio (D17): texto neutro, sale si la API lo dice (una vez por pestaña, nunca en /confianza), registra
// la exposición y la respuesta por separado, y «Sí, vamos» abre /sesion?origen=popup_random.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { popupFalso, reiniciarConfianzaFalsa } from "../../mocks/confianza";
import { manejadores } from "../../mocks/manejadores";
import { crearClienteApi } from "../lib/api";
import { abrirApp, URL_API } from "../practica/pruebas-utiles";
import { TOKEN_SIMULADO, type FuenteSesion } from "../sesion/fuentes";
import { ProveedorSesion } from "../sesion/sesion";
import { InvitacionPractica } from "./InvitacionPractica";

const servidor = setupServer(...manejadores);
const pedidos: string[] = [];
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
beforeEach(() => {
  reiniciarConfianzaFalsa();
  popupFalso(true);
  window.sessionStorage.clear();
  pedidos.length = 0;
  servidor.events.on("request:start", async ({ request }) => {
    if (request.url.includes("/v1/confianza/popup")) {
      const cuerpo = request.method === "POST" ? await request.clone().text() : "";
      pedidos.push(`${request.method} ${new URL(request.url).pathname}${cuerpo ? ` ${cuerpo}` : ""}`);
    }
  });
});
afterEach(() => {
  cleanup();
  servidor.resetHandlers();
  servidor.events.removeAllListeners();
  popupFalso(false);
});
afterAll(() => servidor.close());

function Ubicacion() {
  const { pathname, search } = useLocation();
  return <p data-testid="ubicacion">{pathname + search}</p>;
}

/** La invitación sola, con /sesion como destino. */
function montar(token: string = TOKEN_SIMULADO.usuario, ruta = "/sesion?vista=resumen") {
  const clienteQuery = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  const fuente: FuenteSesion = {
    leer: async () => ({ usuarioId: token, token }),
    escuchar: () => () => {},
    cerrar: async () => {},
  };
  const api = crearClienteApi({ baseUrl: URL_API, obtenerToken: async () => token });
  return render(
    <QueryClientProvider client={clienteQuery}>
      <ProveedorSesion fuente={fuente} api={api}>
        <MemoryRouter initialEntries={[ruta]}>
          <Routes>
            <Route path="/confianza/*" element={<InvitacionPractica />} />
            <Route path="/chat" element={<InvitacionPractica />} />
            <Route path="/progreso" element={<InvitacionPractica />} />
            <Route path="/perfil" element={<InvitacionPractica />} />
            <Route path="/sesion" element={<><InvitacionPractica /><Ubicacion /></>} />
          </Routes>
        </MemoryRouter>
      </ProveedorSesion>
    </QueryClientProvider>,
  );
}

describe("Invitación a practicar", () => {
  it("sale al entrar con texto neutro, registra que se mostró y «Sí, vamos» abre la sesión con su origen", async () => {
    montar();
    const dialogo = await screen.findByRole("dialog", { name: "¿Practicamos 5 minutos ahora?" });
    expect(dialogo.getAttribute("aria-modal")).toBe("true");
    // Es el instrumento: no habla del estudio, de la medición ni de los juegos de confianza.
    expect(dialogo.textContent).not.toMatch(/azar|estudio|medici|confianza|juego|prosocial|Cuidadores/i);
    expect(within(dialogo).getAllByRole("button").map((b) => b.textContent)).toEqual(["Sí, vamos", "Ahora no"]);
    await waitFor(() => expect(pedidos).toEqual(["GET /v1/confianza/popup", "POST /v1/confianza/popup/visto"]));
    expect(document.activeElement?.textContent).toBe("Sí, vamos");
    fireEvent.click(screen.getByRole("button", { name: "Sí, vamos" }));
    expect(screen.getByTestId("ubicacion").textContent).toBe("/sesion?origen=popup_random");
    expect(screen.queryByRole("dialog")).toBeNull();
    await waitFor(() => expect(pedidos.at(-1)).toBe('POST /v1/confianza/popup/respuesta {"acepto":true}'));
  });

  it("«Ahora no» y Escape la cierran, y no vuelve a salir en la misma pestaña", async () => {
    const { unmount } = montar();
    await screen.findByRole("dialog");
    fireEvent.click(screen.getByRole("button", { name: "Ahora no" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    await waitFor(() => expect(pedidos.at(-1)).toBe('POST /v1/confianza/popup/respuesta {"acepto":false}'));
    unmount();

    pedidos.length = 0;
    montar();
    await new Promise((r) => setTimeout(r, 50));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(pedidos).toEqual([]); // ni siquiera pregunta

    cleanup();
    window.sessionStorage.clear();
    reiniciarConfianzaFalsa();
    montar();
    await screen.findByRole("dialog");
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    await waitFor(() => expect(pedidos.at(-1)).toBe('POST /v1/confianza/popup/respuesta {"acepto":false}'));
  });

  it("solo sale en Hoy: nunca en /confianza, el chat, Progreso ni Perfil", async () => {
    for (const ruta of ["/confianza", "/confianza/resultados", "/chat", "/progreso", "/perfil"]) {
      montar(TOKEN_SIMULADO.usuario, ruta);
      await new Promise((r) => setTimeout(r, 50));
      expect(screen.queryByRole("dialog")).toBeNull();
      cleanup();
    }
    expect(pedidos).toEqual([]);
  });

  it("no sale si a la persona no le tocó (o si la API falla)", async () => {
    servidor.use(http.get("*/v1/confianza/popup", () => HttpResponse.json({ mostrar: false })));
    montar();
    await waitFor(() => expect(pedidos).toEqual(["GET /v1/confianza/popup"]));
    expect(screen.queryByRole("dialog")).toBeNull();

    cleanup();
    servidor.use(http.get("*/v1/confianza/popup", () => HttpResponse.json({}, { status: 500 })));
    montar();
    await new Promise((r) => setTimeout(r, 50));
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("en la app sale en «Hoy» del usuario; al admin nunca se le pregunta", async () => {
    abrirApp("/sesion?vista=resumen");
    expect(await screen.findByRole("dialog", { name: "¿Practicamos 5 minutos ahora?" })).toBeTruthy();
    cleanup();
    window.sessionStorage.clear();
    pedidos.length = 0;
    montar(TOKEN_SIMULADO.admin);
    await new Promise((r) => setTimeout(r, 50));
    expect(pedidos).toEqual([]);
  });
});

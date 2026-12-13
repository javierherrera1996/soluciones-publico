// @vitest-environment jsdom
// Hoy con la sesión del día hecha: aviso de «sesión completa» y tres extras opcionales del mismo peso.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";
import sesionHoy from "../../../../contratos/ejemplos/sesion_hoy.json";
import { manejadores } from "../../../mocks/manejadores";
import { crearClienteApi } from "../../lib/api";
import { Sesion } from "../../paginas/Sesion";
import { URL_API } from "../../practica/pruebas-utiles";
import { TOKEN_SIMULADO, type FuenteSesion } from "../fuentes";
import { ProveedorSesion } from "../sesion";
import { fechaBogota } from "./hechosLocales";

const servidor = setupServer(...manejadores);
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
afterEach(() => {
  cleanup();
  servidor.resetHandlers();
});
afterAll(() => servidor.close());

function abrir(ruta = "/sesion") {
  servidor.use(
    http.get("*/v1/sesion/hoy", () =>
      HttpResponse.json({
        ...sesionHoy,
        fecha: fechaBogota(),
        momentos: sesionHoy.momentos.map((m) => ({ ...m, estado: "hecho" })),
        hechos: 3,
        completa: true,
      }),
    ),
  );
  const fuente: FuenteSesion = {
    leer: async () => ({ usuarioId: TOKEN_SIMULADO.usuario, token: TOKEN_SIMULADO.usuario }),
    escuchar: () => () => {},
    cerrar: async () => {},
  };
  const api = crearClienteApi({ baseUrl: URL_API, obtenerToken: async () => TOKEN_SIMULADO.usuario });
  const cliente = new QueryClient({ defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } } });
  render(
    <QueryClientProvider client={cliente}>
      <ProveedorSesion fuente={fuente} api={api}>
        <MemoryRouter initialEntries={[ruta]}>
          <Routes>
            <Route path="/sesion" element={<Sesion />} />
          </Routes>
        </MemoryRouter>
      </ProveedorSesion>
    </QueryClientProvider>,
  );
}

describe("cierre del día en Hoy", () => {
  it("con todo hecho, avisa que terminó y ofrece tres extras clicables del mismo peso", async () => {
    abrir();
    expect(await screen.findByText("Sesión de hoy completa.")).toBeTruthy();
    expect(screen.getByText("Ya hiciste tu práctica de hoy.", { exact: false })).toBeTruthy();
    const rutas = ["Caso con la IA", "Escucha y decide", "Juego de confianza"].map(
      (t) => screen.getByRole("link", { name: new RegExp(t) }).getAttribute("href"),
    );
    expect(rutas).toEqual(["/jugar/conversacion", "/jugar/escucha", "/confianza"]);
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
  });

  it("no deja botones que compitan: ni «Seguir practicando» ni «Practicar con audio» ni la barra de avance", async () => {
    abrir();
    await screen.findByText("Sesión de hoy completa.");
    expect(screen.queryByRole("link", { name: "Seguir practicando" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Practicar con audio" })).toBeNull();
    expect(screen.queryByRole("group", { name: "Avance de hoy" })).toBeNull();
    expect(screen.queryByRole("heading", { name: "¡Todo listo por hoy!" })).toBeNull();
  });
});

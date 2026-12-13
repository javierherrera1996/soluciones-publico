// @vitest-environment jsdom
// Sesión de hoy (agente T, SPEC §8.6) contra los manejadores de MSW: tarjetas, Empezar, ?hecho= y celebración.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";
import sesionHoy from "../../../contratos/ejemplos/sesion_hoy.json";
import { manejadores } from "../../mocks/manejadores";
import { crearClienteApi } from "../lib/api";
import { URL_API } from "../practica/pruebas-utiles";
import { comprobarSesionHoy } from "../sesion/hoy/tipos";
import { TOKEN_SIMULADO, type FuenteSesion } from "../sesion/fuentes";
import { ProveedorSesion } from "../sesion/sesion";
import { Sesion } from "./Sesion";
import { fechaBogota } from "../sesion/hoy/hechosLocales";

const servidor = setupServer(...manejadores);
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
afterEach(() => {
  cleanup();
  servidor.resetHandlers();
  sessionStorage.clear();
});
afterAll(() => servidor.close());

function Ubicacion() {
  const { pathname, search } = useLocation();
  return <p data-testid="ubicacion">{`${pathname}${search}`}</p>;
}

function abrir(ruta = "/sesion?vista=resumen") {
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
            <Route path="*" element={<h1>Otra pantalla</h1>} />
          </Routes>
          <Ubicacion />
        </MemoryRouter>
      </ProveedorSesion>
    </QueryClientProvider>,
  );
}

const ubicacion = () => screen.getByTestId("ubicacion").textContent;
const tarjeta = (nombre: string) => screen.getByRole("listitem", { name: nombre });

/** Guarda el cuerpo de cada POST /v1/practica/inicio; responde con `estado` (204 si no se dice). */
function inicio(estado = 204) {
  const cuerpos: unknown[] = [];
  servidor.use(
    http.post("*/v1/practica/inicio", async ({ request }) => {
      cuerpos.push(await request.json());
      return estado === 204 ? new HttpResponse(null, { status: 204 }) : HttpResponse.json({}, { status: estado });
    }),
  );
  return cuerpos;
}

describe("Sesión de hoy", () => {
  it("abre directamente el primer juego pendiente al entrar en Hoy", async () => {
    const cuerpos = inicio();
    abrir("/sesion");
    await waitFor(() => expect(ubicacion()).toBe("/jugar/termometro?habilidad=manejo_conflicto&momento=reto"));
    await waitFor(() => expect(cuerpos).toEqual([{ origen: "boton_normal" }]));
  });

  it("encadena el reto al terminar el calentamiento sin registrar otro inicio", async () => {
    const cuerpos = inicio();
    servidor.use(
      http.get("*/v1/sesion/hoy", () => HttpResponse.json({
        ...sesionHoy,
        fecha: fechaBogota(), // el ejemplo trae una fecha fija; lo hecho en la visita solo cuenta si la sesión es de hoy
        momentos: sesionHoy.momentos.map((m) => ({ ...m, estado: "pendiente" })),
        hechos: 0,
      })),
    );
    abrir("/sesion?hecho=calentamiento");
    await waitFor(() => expect(ubicacion()).toBe("/jugar/termometro?habilidad=manejo_conflicto&momento=reto"));
    expect(cuerpos).toEqual([]);
  });

  it("muestra los tres momentos con su juego, habilidad y dimensión, y el avance", async () => {
    abrir();
    expect(await screen.findByRole("heading", { level: 1, name: "Sesión de hoy" })).toBeTruthy();
    await screen.findByRole("listitem", { name: "Calentamiento" });
    expect(screen.getByText(/Llevas/).textContent).toBe("Llevas 1 de 3");
    expect(screen.getByRole("progressbar", { name: "Momentos hechos" }).getAttribute("aria-valuenow")).toBe("1");

    const calentamiento = within(tarjeta("Calentamiento"));
    expect(calentamiento.getByText("✓ Hecho")).toBeTruthy();
    expect(calentamiento.queryByRole("button")).toBeNull();

    const reto = within(tarjeta("Reto"));
    expect(reto.getByText("Ahora")).toBeTruthy();
    expect(reto.getByText(/Termómetro del ciudadano/)).toBeTruthy();
    expect(reto.getByText("Socioemocionales")).toBeTruthy();
    expect(reto.getByText(/Manejo de conflicto/)).toBeTruthy();
    expect(reto.getByRole("button", { name: "Empezar reto" })).toBeTruthy();

    const bonus = within(tarjeta("Bonus"));
    expect(bonus.getByText("Después")).toBeTruthy();
    expect(bonus.getByText("XP doble")).toBeTruthy();
    expect(bonus.getByText("Técnicas")).toBeTruthy();

    // La pausa activa sugerida lleva a /pausa.
    fireEvent.click(screen.getByRole("button", { name: "Tomar una pausa" }));
    await waitFor(() => expect(ubicacion()).toBe("/pausa"));
  });

  it("Empezar avisa con boton_normal y abre el juego con la habilidad y el momento", async () => {
    const cuerpos = inicio();
    abrir();
    fireEvent.click(await screen.findByRole("button", { name: "Empezar reto" }));
    await waitFor(() => expect(ubicacion()).toBe("/jugar/termometro?habilidad=manejo_conflicto&momento=reto"));
    expect(cuerpos).toEqual([{ origen: "boton_normal" }]);
  });

  it("si llegó desde un aviso al azar (?origen=popup_random), lo dice al empezar", async () => {
    const cuerpos = inicio();
    abrir("/sesion?origen=popup_random&vista=resumen");
    fireEvent.click(await screen.findByRole("button", { name: "Empezar reto" }));
    await waitFor(() => expect(ubicacion()).toMatch(/^\/jugar\/termometro\?/));
    expect(cuerpos).toEqual([{ origen: "popup_random" }]);
  });

  it("si POST /v1/practica/inicio todavía no existe (404), igual abre el juego", async () => {
    inicio(404);
    abrir();
    fireEvent.click(await screen.findByRole("button", { name: "Empezar reto" }));
    await waitFor(() => expect(ubicacion()).toBe("/jugar/termometro?habilidad=manejo_conflicto&momento=reto"));
  });

  it("al volver con ?hecho=reto marca el reto, celebra y deja el bonus listo para empezar", async () => {
    abrir("/sesion?hecho=reto");
    expect(await screen.findByRole("heading", { name: "¡Sesión completa!" })).toBeTruthy();
    expect(within(tarjeta("Reto")).getByText("✓ Hecho")).toBeTruthy();
    expect(within(tarjeta("Bonus")).getByText("Ahora")).toBeTruthy();
    expect(screen.getByText(/Llevas/).textContent).toBe("Llevas 2 de 3");
    // Quita ?hecho de la dirección para que recargar no lo repita.
    await waitFor(() => expect(ubicacion()).toBe("/sesion"));
    // Avanza solo: el foco queda en el siguiente momento.
    await waitFor(() => expect(document.activeElement?.textContent).toBe("Bonus"));
  });

  it("con los tres momentos hechos dice que todo está listo por hoy", async () => {
    servidor.use(
      http.get("*/v1/sesion/hoy", () =>
        HttpResponse.json({
          ...sesionHoy,
          momentos: sesionHoy.momentos.map((m) => ({ ...m, estado: "hecho" })),
          hechos: 3,
          completa: true,
          pausa_activa: null,
        }),
      ),
    );
    abrir();
    expect(await screen.findByText("Sesión de hoy completa.")).toBeTruthy();
    expect(screen.getByRole("link", { name: /Escucha y decide/ })).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Empezar/ })).toBeNull();
    expect(screen.queryByRole("button", { name: "Tomar una pausa" })).toBeNull();
  });

  it("si la API falla, lo dice y deja reintentar", async () => {
    servidor.use(
      http.get("*/v1/sesion/hoy", () =>
        HttpResponse.json({ error: { codigo: "NO_DISPONIBLE", mensaje: "El servicio no está disponible.", reintentable: false } }, { status: 503 }),
      ),
    );
    abrir();
    expect(await screen.findByRole("heading", { name: "No pudimos armar tu sesión" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Reintentar" })).toBeTruthy();
  });
});

describe("comprobarSesionHoy", () => {
  it("acepta el ejemplo del contrato", () => {
    expect(comprobarSesionHoy(sesionHoy).momentos).toHaveLength(3);
  });

  it("rechaza momentos fuera de orden o rutas que no son internas", () => {
    const [a, b, c] = sesionHoy.momentos;
    expect(() => comprobarSesionHoy({ ...sesionHoy, momentos: [b, a, c] })).toThrow();
    expect(() => comprobarSesionHoy({ ...sesionHoy, momentos: [{ ...a, ruta: "//otro.sitio" }, b, c] })).toThrow();
    expect(() => comprobarSesionHoy({ ...sesionHoy, momentos: [a, b] })).toThrow();
  });
});

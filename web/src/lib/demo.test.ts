import { setupServer } from "msw/node";
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import demoSesion from "../../../contratos/ejemplos/demo_sesion.json";
import { manejadores } from "../../mocks/manejadores";
import { abrirSesionDemo, DemoNoDisponible, MENSAJE_DEMO_NO_DISPONIBLE, pedirTokensDemo } from "./demo";

const API = "https://api.ejemplo.test";

function json(estado: number, cuerpo: unknown): Response {
  return new Response(typeof cuerpo === "string" ? cuerpo : JSON.stringify(cuerpo), {
    status: estado,
    headers: { "Content-Type": typeof cuerpo === "string" ? "text/html" : "application/json" },
  });
}

describe("pedirTokensDemo", () => {
  it("manda POST /v1/demo/sesion con el rol y sin Authorization", async () => {
    const fetchFalso = vi.fn(async () => json(200, { access_token: "a", refresh_token: "b" }));

    await expect(pedirTokensDemo("admin", { apiUrl: `${API}/`, fetch: fetchFalso })).resolves.toEqual({
      access_token: "a",
      refresh_token: "b",
    });
    const [url, init] = fetchFalso.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe(`${API}/v1/demo/sesion`);
    expect(init.method).toBe("POST");
    expect(init.body).toBe('{"rol":"admin"}');
    expect((init.headers as Record<string, string>).Authorization).toBeUndefined();
  });

  it.each([
    ["la API responde con error", async () => json(503, { error: { codigo: "LLM_NO_DISPONIBLE", mensaje: "x", reintentable: true } })],
    ["la ruta no existe", async () => json(404, { detail: "Not Found" })],
    ["no hay conexión", async () => Promise.reject(new TypeError("Failed to fetch"))],
    ["responde algo fuera del contrato", async () => json(200, { access_token: "solo-uno" })],
    ["responde el index.html del front", async () => json(200, "<!doctype html><html></html>")],
  ])("lanza DemoNoDisponible si %s", async (_caso, respuesta) => {
    const error = await pedirTokensDemo("usuario", { apiUrl: API, fetch: vi.fn(respuesta) }).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(DemoNoDisponible);
    expect((error as Error).message).toBe(MENSAJE_DEMO_NO_DISPONIBLE);
  });
});

describe("abrirSesionDemo", () => {
  it("carga los tokens con setSession", async () => {
    const setSession = vi.fn(async () => ({ data: { session: {}, user: {} }, error: null }));
    await abrirSesionDemo({ setSession } as never, { access_token: "a", refresh_token: "b" });
    expect(setSession).toHaveBeenCalledWith({ access_token: "a", refresh_token: "b" });
  });

  it("lanza DemoNoDisponible si setSession falla o no deja sesión", async () => {
    const conError = vi.fn(async () => ({ data: { session: null, user: null }, error: new Error("Invalid Refresh Token") }));
    const sinSesion = vi.fn(async () => ({ data: { session: null, user: null }, error: null }));
    const lanza = vi.fn(async () => {
      throw new Error("red");
    });
    for (const setSession of [conError, sinSesion, lanza]) {
      await expect(abrirSesionDemo({ setSession } as never, { access_token: "a", refresh_token: "b" })).rejects.toBeInstanceOf(
        DemoNoDisponible,
      );
    }
  });
});

describe("servidor falso", () => {
  const servidor = setupServer(...manejadores);
  beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
  afterAll(() => servidor.close());

  it("POST /v1/demo/sesion responde demo_sesion.json", async () => {
    await expect(pedirTokensDemo("usuario", { apiUrl: API })).resolves.toEqual(demoSesion);
  });
});

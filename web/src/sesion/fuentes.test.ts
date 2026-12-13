// @vitest-environment jsdom
import type { SupabaseClient } from "@supabase/supabase-js";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DemoNoDisponible } from "../lib/demo";
import { AVISO_ENLACE_VENCIDO, AVISO_REGRESO_FALLIDO, quitarParametrosDeRegreso } from "../lib/supabase";
import { fuenteSimulada, fuenteSupabase, rolDeTokenSimulado, TOKEN_SIMULADO } from "./fuentes";

function almacenEnMemoria(): Storage {
  const datos = new Map<string, string>();
  return {
    get length() {
      return datos.size;
    },
    clear: () => datos.clear(),
    getItem: (k) => datos.get(k) ?? null,
    key: (i) => [...datos.keys()][i] ?? null,
    removeItem: (k) => void datos.delete(k),
    setItem: (k, v) => void datos.set(k, v),
  };
}

describe("fuenteSimulada", () => {
  it("entra con el rol elegido (demo en modo mocks), avisa y sale", async () => {
    const almacen = almacenEnMemoria();
    const fuente = fuenteSimulada(() => almacen);
    const oyente = vi.fn();
    fuente.escuchar(oyente);

    expect(await fuente.leer()).toBeNull();
    await fuente.entrarDemo?.("admin");
    expect(oyente).toHaveBeenLastCalledWith({ usuarioId: TOKEN_SIMULADO.admin, token: TOKEN_SIMULADO.admin });
    expect(rolDeTokenSimulado((await fuente.leer())?.token)).toBe("admin");

    await fuente.cerrar();
    expect(oyente).toHaveBeenLastCalledWith(null);
    expect(await fuente.leer()).toBeNull();
  });

  it("ignora tokens que no son de la sesión simulada", () => {
    expect(rolDeTokenSimulado("token-de-ejemplo")).toBeNull();
    expect(rolDeTokenSimulado(undefined)).toBeNull();
  });
});

const API = "https://api.ejemplo.test";

type AuthFalso = {
  initialize: ReturnType<typeof vi.fn>;
  getSession: ReturnType<typeof vi.fn>;
  setSession: ReturnType<typeof vi.fn>;
  verifyOtp: ReturnType<typeof vi.fn>;
};

function clienteFalso(auth: Partial<AuthFalso>): SupabaseClient {
  return {
    auth: {
      initialize: vi.fn(async () => ({ error: null })),
      getSession: vi.fn(async () => ({ data: { session: null }, error: null })),
      setSession: vi.fn(async () => ({ data: { session: { access_token: "a" }, user: {} }, error: null })),
      ...auth,
    },
  } as unknown as SupabaseClient;
}

function json(estado: number, cuerpo: unknown): Response {
  return new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } });
}

describe("fuenteSupabase: demo", () => {
  it("pide los tokens a la API y los carga con setSession", async () => {
    const fetchFalso = vi.fn(async () => json(200, { access_token: "acceso-demo", refresh_token: "refresco-demo" }));
    const setSession = vi.fn(async () => ({ data: { session: { access_token: "acceso-demo" }, user: {} }, error: null }));
    const fuente = fuenteSupabase(clienteFalso({ setSession }), { apiUrl: API, fetch: fetchFalso });

    await fuente.entrarDemo?.("usuario");

    const [url, init] = fetchFalso.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe(`${API}/v1/demo/sesion`);
    expect(init.method).toBe("POST");
    expect(init.body).toBe('{"rol":"usuario"}');
    expect(setSession).toHaveBeenCalledWith({ access_token: "acceso-demo", refresh_token: "refresco-demo" });
  });

  it("si Supabase rechaza los tokens, lanza DemoNoDisponible", async () => {
    const fetchFalso = vi.fn(async () => json(200, { access_token: "a", refresh_token: "b" }));
    const setSession = vi.fn(async () => ({ data: { session: null, user: null }, error: new Error("Invalid JWT") }));
    const fuente = fuenteSupabase(clienteFalso({ setSession }), { apiUrl: API, fetch: fetchFalso });

    await expect(fuente.entrarDemo?.("admin")).rejects.toBeInstanceOf(DemoNoDisponible);
  });
});

describe("fuenteSupabase: regreso de Google o Microsoft", () => {
  afterEach(() => window.history.replaceState(null, "", "/"));

  it("si el regreso falló, limpia ?code= y avisa", async () => {
    window.history.replaceState(null, "", "/?code=abc&sb_flow_id=f1&otra=1");
    const fuente = fuenteSupabase(
      clienteFalso({ initialize: vi.fn(async () => ({ error: new Error("PKCE exchange failed") })) }),
      { apiUrl: API },
    );

    await expect(fuente.revisarRegreso?.()).resolves.toBe(AVISO_REGRESO_FALLIDO);
    expect(window.location.search).toBe("?otra=1");
  });

  it("un ?code= que no terminó en sesión también avisa", async () => {
    window.history.replaceState(null, "", "/?code=sin-verificador");
    const fuente = fuenteSupabase(clienteFalso({}), { apiUrl: API });

    await expect(fuente.revisarRegreso?.()).resolves.toBe(AVISO_REGRESO_FALLIDO);
    expect(window.location.href).toBe(`${window.location.origin}/`);
  });

  it("el enlace del correo (?token_hash=…&type=email) abre la sesión en cualquier navegador y limpia la URL", async () => {
    window.history.replaceState(null, "", "/?token_hash=abc123&type=email");
    const verifyOtp = vi.fn(async () => ({ data: { session: { access_token: "a" }, user: {} }, error: null }));
    const initialize = vi.fn(async () => ({ error: null }));
    const fuente = fuenteSupabase(clienteFalso({ verifyOtp, initialize }), { apiUrl: API });

    await expect(fuente.revisarRegreso?.()).resolves.toBeNull();
    expect(verifyOtp).toHaveBeenCalledWith({ token_hash: "abc123", type: "email" });
    expect(initialize).not.toHaveBeenCalled();
    expect(window.location.href).toBe(`${window.location.origin}/`);
  });

  it("un enlace del correo ya usado o vencido avisa que entre con su correo y contraseña", async () => {
    window.history.replaceState(null, "", "/?token_hash=usado&type=email");
    const verifyOtp = vi.fn(async () => ({ data: { session: null, user: null }, error: { message: "Token has expired or is invalid" } }));
    const fuente = fuenteSupabase(clienteFalso({ verifyOtp }), { apiUrl: API });

    await expect(fuente.revisarRegreso?.()).resolves.toBe(AVISO_ENLACE_VENCIDO);
    expect(window.location.search).toBe("");
  });

  it("un ?type= sin token_hash no es un regreso: no avisa ni se borra", async () => {
    window.history.replaceState(null, "", "/jugar?type=rapido");
    const verifyOtp = vi.fn();
    const fuente = fuenteSupabase(clienteFalso({ verifyOtp }), { apiUrl: API });

    await expect(fuente.revisarRegreso?.()).resolves.toBeNull();
    expect(verifyOtp).not.toHaveBeenCalled();
    expect(window.location.search).toBe("?type=rapido");
  });

  it("sin parámetros de regreso no avisa ni toca la URL", async () => {
    window.history.replaceState(null, "", "/ingresar?x=1#seccion");
    const initialize = vi.fn(async () => ({ error: null }));
    const fuente = fuenteSupabase(clienteFalso({ initialize }), { apiUrl: API });

    await expect(fuente.revisarRegreso?.()).resolves.toBeNull();
    expect(initialize).toHaveBeenCalled();
    expect(window.location.pathname + window.location.search + window.location.hash).toBe("/ingresar?x=1#seccion");
  });
});

describe("quitarParametrosDeRegreso", () => {
  afterEach(() => window.history.replaceState(null, "", "/"));

  it("quita los errores de OAuth de la búsqueda y del hash, y deja lo demás", () => {
    window.history.replaceState(null, "", "/?error=access_denied&error_description=cancelado#error_code=403&tab=2");
    expect(quitarParametrosDeRegreso()).toBe(true);
    expect(window.location.search).toBe("");
    expect(window.location.hash).toBe("#tab=2");
    expect(quitarParametrosDeRegreso()).toBe(false);
  });
});

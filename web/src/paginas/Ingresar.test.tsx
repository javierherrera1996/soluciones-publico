// @vitest-environment jsdom
// 00 · Ingreso con la sesión real (fuenteSupabase) sobre un Supabase simulado y una API simulada con fetch.
import type { Session, SupabaseClient } from "@supabase/supabase-js";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import yoAdmin from "../../../contratos/ejemplos/yo.admin.json";
import yoUsuario from "../../../contratos/ejemplos/yo.json";
import { config } from "../config";
import { crearClienteApi } from "../lib/api";
import { MENSAJE_DEMO_NO_DISPONIBLE } from "../lib/demo";
import { fuenteSupabase } from "../sesion/fuentes";
import { GuardaInvitado } from "../sesion/guardas";
import { ProveedorSesion } from "../sesion/sesion";
import { Ingresar } from "./Ingresar";

afterEach(cleanup);

const API = "https://api.ejemplo.test";
const SIN_PERFIL = { error: { codigo: "NO_AUTENTICADO", mensaje: "Tu cuenta todavía no tiene perfil. Vuelve a entrar.", reintentable: false } };

function sesionDe(token: string): Session {
  return { access_token: token, refresh_token: `refresco-${token}`, user: { id: `id-${token}` } } as Session;
}

/** Lo que fuenteSupabase usa de supabase-js: sesión en memoria y aviso a onAuthStateChange. */
function supabaseFalso(inicial: Session | null = null) {
  let sesion = inicial;
  const oyentes = new Set<(evento: string, s: Session | null) => void>();
  const avisar = (evento: string) => oyentes.forEach((oyente) => oyente(evento, sesion));
  const auth = {
    initialize: vi.fn(async () => ({ error: null })),
    getSession: vi.fn(async () => ({ data: { session: sesion }, error: null })),
    onAuthStateChange: vi.fn((oyente: (evento: string, s: Session | null) => void) => {
      oyentes.add(oyente);
      return { data: { subscription: { unsubscribe: () => oyentes.delete(oyente) } } };
    }),
    setSession: vi.fn(async ({ access_token }: { access_token: string; refresh_token: string }) => {
      sesion = sesionDe(access_token);
      setTimeout(() => avisar("SIGNED_IN"), 0);
      return { data: { session: sesion, user: sesion.user }, error: null };
    }),
    signOut: vi.fn(async () => {
      sesion = null;
      avisar("SIGNED_OUT");
      return { error: null };
    }),
  };
  return { auth, cliente: { auth } as unknown as SupabaseClient };
}

type Respuesta = Response | Promise<Response>;

/** API simulada: la demo devuelve un token por rol y /v1/yo responde según ese token. */
function apiFalsa({ demo, yo }: { demo?: (rol: string) => Respuesta; yo?: (token: string) => Respuesta } = {}) {
  return vi.fn(async (entrada: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const url = String(entrada);
    if (url === `${API}/v1/demo/sesion` && init?.method === "POST") {
      const { rol } = JSON.parse(String(init.body)) as { rol: string };
      return demo ? demo(rol) : Response.json({ access_token: `token-${rol}`, refresh_token: `refresco-${rol}` });
    }
    if (url === `${API}/v1/yo`) {
      const token = ((init?.headers ?? {}) as Record<string, string>).Authorization?.replace("Bearer ", "") ?? "";
      if (yo) return yo(token);
      if (token === "token-admin") return Response.json(yoAdmin);
      if (token === "token-usuario") return Response.json(yoUsuario);
      return Response.json(SIN_PERFIL, { status: 401 });
    }
    return Response.json({ detail: "Not Found" }, { status: 404 });
  });
}

function Ubicacion() {
  return <p data-testid="ubicacion">{useLocation().pathname}</p>;
}

function abrir({ supabase = supabaseFalso(), fetch = apiFalsa() } = {}) {
  const fuente = fuenteSupabase(supabase.cliente, { apiUrl: API, fetch });
  const api = crearClienteApi({ baseUrl: API, obtenerToken: async () => (await fuente.leer())?.token ?? null, fetch });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ProveedorSesion fuente={fuente} api={api}>
        <MemoryRouter initialEntries={["/ingresar"]}>
          <Routes>
            <Route element={<GuardaInvitado />}>
              <Route path="/ingresar" element={<Ingresar />} />
            </Route>
            <Route path="/sesion" element={<h1>Sesión de hoy</h1>} />
            <Route path="/panel" element={<h1>Panel</h1>} />
          </Routes>
          <Ubicacion />
        </MemoryRouter>
      </ProveedorSesion>
    </QueryClientProvider>,
  );
  return { supabase, fetch };
}

const ubicacion = () => screen.getByTestId("ubicacion").textContent;
const boton = (nombre: RegExp) => screen.findByRole("button", { name: nombre });

describe("00 · Ingreso", () => {
  it("el héroe dice qué es Cuidadores Play; «Probar como usuario» es el botón principal y el admin, un enlace discreto", async () => {
    abrir();
    expect(await screen.findByRole("heading", { level: 1, name: "Cuidadores Play" })).toBeTruthy();
    expect(screen.getByText(/práctica diaria de 5 minutos para servidores públicos/i)).toBeTruthy();
    expect(screen.getByText(/basados en el Manual de Servicio a la Ciudadanía. No sirve para evaluar a nadie/i)).toBeTruthy();
    expect(within(screen.getByRole("list", { name: "Beneficios" })).getAllByRole("listitem")).toHaveLength(3);
    expect((await boton(/probar como usuario/i)).className).toContain("boton-principal");
    const admin = await boton(/ver panel de administración \(demo\)/i);
    expect(admin.className).not.toContain("boton");
    expect(admin.closest("p")?.textContent).toMatch(/¿eres de la secretaría\?/i);
  });

  it("el enlace «Ver panel de administración (demo)» pide la sesión demo, la carga con setSession y lleva a /panel", async () => {
    const { supabase, fetch } = abrir();
    fireEvent.click(await boton(/ver panel de administración/i));

    await waitFor(() => expect(ubicacion()).toBe("/panel"));
    const [url, init] = fetch.mock.calls[0];
    expect(url).toBe(`${API}/v1/demo/sesion`);
    expect(init?.body).toBe('{"rol":"admin"}');
    expect(((init?.headers ?? {}) as Record<string, string>).Authorization).toBeUndefined();
    expect(supabase.auth.setSession).toHaveBeenCalledWith({ access_token: "token-admin", refresh_token: "refresco-admin" });
    expect(fetch.mock.calls.some(([u]) => u === `${API}/v1/yo`)).toBe(true);
  });

  it("«Probar como usuario» lleva a la sesión de hoy (/sesion)", async () => {
    const { supabase } = abrir();
    fireEvent.click(await boton(/probar como usuario/i));

    await waitFor(() => expect(ubicacion()).toBe("/sesion"));
    expect(supabase.auth.setSession).toHaveBeenCalledWith({ access_token: "token-usuario", refresh_token: "refresco-usuario" });
  });

  it("mientras la demo responde, el botón dice «Entrando…» y nada más se puede tocar", async () => {
    let responder: (r: Response) => void = () => {};
    const fetch = apiFalsa({ demo: () => new Promise<Response>((r) => (responder = r)) });
    abrir({ fetch });
    fireEvent.click(await boton(/probar como usuario/i));

    const cargando = await boton(/entrando/i);
    expect(cargando.getAttribute("aria-busy")).toBe("true");
    for (const b of screen.getAllByRole("button")) expect((b as HTMLButtonElement).disabled).toBe(true);

    responder(Response.json({ access_token: "token-usuario", refresh_token: "r" }));
    await waitFor(() => expect(ubicacion()).toBe("/sesion"));
  });

  it("si la API de la demo falla, muestra el aviso en español y no llama setSession", async () => {
    const fetch = apiFalsa({ demo: () => Response.json({ error: { codigo: "LLM_NO_DISPONIBLE", mensaje: "x", reintentable: true } }, { status: 503 }) });
    const { supabase } = abrir({ fetch });
    fireEvent.click(await boton(/ver panel de administración/i));

    expect((await screen.findByRole("alert")).textContent).toBe(MENSAJE_DEMO_NO_DISPONIBLE);
    expect(supabase.auth.setSession).not.toHaveBeenCalled();
    expect(ubicacion()).toBe("/ingresar");
    expect(((await boton(/ver panel de administración/i)) as HTMLButtonElement).disabled).toBe(false);
  });

  it("si la API de la demo no está, muestra el mismo aviso", async () => {
    const fetch = apiFalsa({ demo: () => Promise.reject(new TypeError("Failed to fetch")) });
    abrir({ fetch });
    fireEvent.click(await boton(/probar como usuario/i));

    expect((await screen.findByRole("alert")).textContent).toBe(MENSAJE_DEMO_NO_DISPONIBLE);
  });

  it("si /v1/yo responde 401, cierra la sesión de Supabase y muestra el mensaje", async () => {
    const fetch = apiFalsa({ yo: () => Response.json(SIN_PERFIL, { status: 401 }) });
    const { supabase } = abrir({ fetch });
    fireEvent.click(await boton(/probar como usuario/i));

    expect((await screen.findByRole("alert")).textContent).toBe("Tu cuenta todavía no tiene perfil. Vuelve a entrar.");
    expect(supabase.auth.signOut).toHaveBeenCalledWith({ scope: "local" });
    expect(ubicacion()).toBe("/ingresar");

    // Al intentar de nuevo con la misma cuenta, el aviso se va y /v1/yo se vuelve a pedir (no se reusa el 401).
    fireEvent.click(await boton(/probar como usuario/i));
    expect(screen.queryByRole("alert")).toBeNull();
    await waitFor(() => expect(supabase.auth.signOut).toHaveBeenCalledTimes(2));
    expect(fetch.mock.calls.filter(([u]) => u === `${API}/v1/yo`)).toHaveLength(2);
  });

  it("una sesión guardada sin perfil también se cierra al abrir la app", async () => {
    const supabase = supabaseFalso(sesionDe("token-huerfano"));
    abrir({ supabase });

    expect((await screen.findByRole("alert")).textContent).toBe("Tu cuenta todavía no tiene perfil. Vuelve a entrar.");
    expect(supabase.auth.signOut).toHaveBeenCalled();
  });

  it("no muestra «Entrar con Microsoft» sin VITE_INGRESO_MICROSOFT, y sí con la variable", async () => {
    abrir();
    expect(await boton(/entrar con google/i)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /entrar con microsoft/i })).toBeNull();
    cleanup();

    const antes = config.ingresoMicrosoft;
    config.ingresoMicrosoft = true;
    try {
      abrir();
      expect(await boton(/entrar con microsoft/i)).toBeTruthy();
    } finally {
      config.ingresoMicrosoft = antes;
    }
  });
});

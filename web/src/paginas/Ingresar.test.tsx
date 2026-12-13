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
import { MENSAJES_CORREO, motivoDeError } from "../lib/supabase";
import { fuenteSimulada, fuenteSupabase, TOKEN_SIMULADO } from "../sesion/fuentes";
import { GuardaInvitado } from "../sesion/guardas";
import { ProveedorSesion } from "../sesion/sesion";
import { Ingresar } from "./Ingresar";
import { MENSAJE_CONFIRMAR } from "./IngresoCorreo";

afterEach(cleanup);

const API = "https://api.ejemplo.test";
const SIN_PERFIL = { error: { codigo: "NO_AUTENTICADO", mensaje: "Tu cuenta todavía no tiene perfil. Vuelve a entrar.", reintentable: false } };

function sesionDe(token: string): Session {
  return { access_token: token, refresh_token: `refresco-${token}`, user: { id: `id-${token}` } } as Session;
}

type RespuestaAuth = { data: { session: Session | null; user: unknown }; error: unknown };
type Correo = { email: string; password: string; options?: { emailRedirectTo?: string } };

/** Lo que fuenteSupabase usa de supabase-js: sesión en memoria y aviso a onAuthStateChange. */
function supabaseFalso(
  inicial: Session | null = null,
  { entrar, registrar }: { entrar?: (c: Correo) => RespuestaAuth; registrar?: (c: Correo) => RespuestaAuth } = {},
) {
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
    // Correo y contraseña: por defecto entra con token-usuario (perfil usuario) y avisa SIGNED_IN.
    signInWithPassword: vi.fn(async (c: Correo) => {
      const r = entrar ? entrar(c) : { data: { session: sesionDe("token-usuario"), user: {} }, error: null };
      if (r.data.session) {
        sesion = r.data.session;
        setTimeout(() => avisar("SIGNED_IN"), 0);
      }
      return r;
    }),
    signUp: vi.fn(async (c: Correo) => {
      const r = registrar ? registrar(c) : { data: { session: null, user: { identities: [{}] } }, error: null };
      if (r.data.session) {
        sesion = r.data.session;
        setTimeout(() => avisar("SIGNED_IN"), 0);
      }
      return r;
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
  it("pantalla partida: formulario con «Probar como usuario» como botón principal, panel con titular y 3 señales, y el admin como enlace discreto", async () => {
    abrir();
    expect(await screen.findByRole("main")).toBeTruthy();
    expect(screen.getByRole("heading", { level: 1, name: "Entra a practicar" })).toBeTruthy();
    expect(screen.getByText("ConfiApp")).toBeTruthy();
    expect(screen.getByText("5 minutos al día para atender mejor a la ciudadanía")).toBeTruthy();
    expect(screen.getByRole("heading", { level: 2, name: "Cada conversación construye confianza." })).toBeTruthy();
    expect(screen.getByText(/casos reales del Manual de Servicio a la Ciudadanía. Sin evaluaciones: es para aprender/i)).toBeTruthy();
    const senales = within(screen.getByRole("list", { name: "Así es ConfiApp" })).getAllByRole("listitem");
    expect(senales.map((s) => s.textContent)).toEqual(["Basado en el Manual", "5 min al día", "No evalúa tu desempeño"]);
    expect(screen.getByText("Imagen generada con IA")).toBeTruthy();
    expect(screen.getByText("Cuenta de prueba con datos ficticios")).toBeTruthy();
    // La flecha y los destellos son decorativos.
    expect(document.querySelector(".ingreso-flecha")?.getAttribute("aria-hidden")).toBe("true");
    expect((await boton(/probar como usuario/i)).className).toContain("boton-principal");
    expect((await boton(/entrar con google/i)).className).toContain("boton-secundario");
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

/** Error de supabase-js (AuthApiError): code, status y message. */
function errorAuth(code: string, status: number, message: string) {
  return Object.assign(new Error(message), { name: "AuthApiError", code, status, __isAuthError: true });
}

/** Abre «Entrar con correo», elige la pestaña y llena correo y contraseña. */
async function llenarCorreo(pestana: "Entrar" | "Crear cuenta", correo: string, clave: string) {
  const abrirFormulario = await boton(/entrar con correo/i);
  expect(abrirFormulario.getAttribute("aria-expanded")).toBe("false");
  fireEvent.click(abrirFormulario);
  expect(abrirFormulario.getAttribute("aria-expanded")).toBe("true");
  fireEvent.click(screen.getByRole("tab", { name: pestana }));
  fireEvent.change(screen.getByLabelText("Correo"), { target: { value: correo } });
  fireEvent.change(screen.getByLabelText("Contraseña"), { target: { value: clave } });
}

const enviarFormulario = () => fireEvent.submit(screen.getByLabelText("Correo").closest("form")!);

describe("00 · Ingreso con correo", () => {
  it("«Entrar con correo» va con borde bajo Google y despliega las pestañas Entrar y Crear cuenta; «Probar como usuario» sigue siendo el principal", async () => {
    abrir();
    const correo = await boton(/entrar con correo/i);
    expect(correo.className).toContain("boton-secundario");
    expect((await boton(/probar como usuario/i)).className).toContain("boton-principal");
    expect(screen.queryByRole("tablist")).toBeNull();

    fireEvent.click(correo);
    const pestanas = within(screen.getByRole("tablist")).getAllByRole("tab");
    expect(pestanas.map((p) => p.textContent)).toEqual(["Entrar", "Crear cuenta"]);
    expect(pestanas[0].getAttribute("aria-selected")).toBe("true");
    const campoCorreo = screen.getByLabelText("Correo") as HTMLInputElement;
    expect(campoCorreo.type).toBe("email");
    expect(campoCorreo.autocomplete).toBe("email");
    const clave = screen.getByLabelText("Contraseña") as HTMLInputElement;
    expect(clave.type).toBe("password");
    expect(clave.autocomplete).toBe("current-password");
    expect(screen.queryByText(/olvidaste/i)).toBeNull();

    // Mostrar u ocultar la contraseña.
    fireEvent.click(screen.getByRole("button", { name: "Mostrar contraseña" }));
    expect(clave.type).toBe("text");
    fireEvent.click(screen.getByRole("button", { name: "Ocultar contraseña" }));
    expect(clave.type).toBe("password");

    // Crear cuenta: new-password y la ayuda visible, ligada al campo.
    fireEvent.keyDown(pestanas[0], { key: "ArrowRight" });
    expect(screen.getByRole("tab", { name: "Crear cuenta" }).getAttribute("aria-selected")).toBe("true");
    expect(clave.autocomplete).toBe("new-password");
    const ayuda = screen.getByText("Al menos 8 caracteres");
    expect(clave.getAttribute("aria-describedby")).toContain(ayuda.id);
    expect(screen.getByRole("button", { name: "Crear cuenta" }).getAttribute("type")).toBe("submit");
  });

  it("Entrar: llama signInWithPassword con el correo y la contraseña y lleva a /sesion", async () => {
    const { supabase } = abrir();
    await llenarCorreo("Entrar", "  ana@ejemplo.test ", "clave-segura");
    enviarFormulario();

    expect((await boton(/^entrando/i)).getAttribute("aria-busy")).toBe("true");
    await waitFor(() => expect(ubicacion()).toBe("/sesion"));
    expect(supabase.auth.signInWithPassword).toHaveBeenCalledWith({ email: "ana@ejemplo.test", password: "clave-segura" });
  });

  it("Entrar con credenciales inválidas o sin confirmar muestra el error en español", async () => {
    const supabase = supabaseFalso(null, {
      entrar: ({ password }) => ({
        data: { session: null, user: null },
        error:
          password === "mala"
            ? errorAuth("invalid_credentials", 400, "Invalid login credentials")
            : errorAuth("email_not_confirmed", 400, "Email not confirmed"),
      }),
    });
    abrir({ supabase });
    await llenarCorreo("Entrar", "ana@ejemplo.test", "mala");
    enviarFormulario();

    const alerta = await screen.findByRole("alert");
    expect(alerta.textContent).toBe(MENSAJES_CORREO.credenciales);
    expect(alerta.getAttribute("aria-live")).toBe("assertive");
    expect(ubicacion()).toBe("/ingresar");
    expect(((await boton(/^entrar$/i)) as HTMLButtonElement).disabled).toBe(false);

    fireEvent.change(screen.getByLabelText("Contraseña"), { target: { value: "otra-clave" } });
    enviarFormulario();
    await waitFor(() => expect(screen.getByRole("alert").textContent).toBe(MENSAJES_CORREO.sin_confirmar));
  });

  it("Crear cuenta con sesión (confirmación apagada): llama signUp con emailRedirectTo y entra directo", async () => {
    const supabase = supabaseFalso(null, {
      registrar: () => ({ data: { session: sesionDe("token-usuario"), user: { identities: [{}] } }, error: null }),
    });
    abrir({ supabase });
    await llenarCorreo("Crear cuenta", "nuevo@ejemplo.test", "clave-larga-1");
    enviarFormulario();

    expect((await boton(/creando cuenta/i)).getAttribute("aria-busy")).toBe("true");
    await waitFor(() => expect(ubicacion()).toBe("/sesion"));
    expect(supabase.auth.signUp).toHaveBeenCalledWith({
      email: "nuevo@ejemplo.test",
      password: "clave-larga-1",
      options: { emailRedirectTo: window.location.origin },
    });
  });

  it("Crear cuenta sin sesión (confirmación prendida): pide confirmar el correo y deja la pestaña Entrar lista", async () => {
    const { supabase } = abrir();
    await llenarCorreo("Crear cuenta", "nuevo@ejemplo.test", "clave-larga-1");
    enviarFormulario();

    expect((await screen.findByRole("status")).textContent).toBe(MENSAJE_CONFIRMAR);
    expect(supabase.auth.signUp).toHaveBeenCalledTimes(1);
    expect(ubicacion()).toBe("/ingresar");
    expect(screen.getByRole("tab", { name: "Entrar" }).getAttribute("aria-selected")).toBe("true");
    expect((screen.getByLabelText("Correo") as HTMLInputElement).value).toBe("nuevo@ejemplo.test");
    expect((screen.getByLabelText("Contraseña") as HTMLInputElement).value).toBe("");
  });

  it("Crear cuenta con un correo ya registrado lo dice, con la confirmación apagada (error) o prendida (sin identidades)", async () => {
    let llamada = 0;
    const supabase = supabaseFalso(null, {
      registrar: () =>
        ++llamada === 1
          ? { data: { session: null, user: null }, error: errorAuth("user_already_exists", 422, "User already registered") }
          : { data: { session: null, user: { identities: [] } }, error: null },
    });
    abrir({ supabase });
    await llenarCorreo("Crear cuenta", "ana@ejemplo.test", "clave-larga-1");
    enviarFormulario();
    expect((await screen.findByRole("alert")).textContent).toBe("Ya existe una cuenta con ese correo: entra en la pestaña Entrar.");

    enviarFormulario();
    await waitFor(() => expect(supabase.auth.signUp).toHaveBeenCalledTimes(2));
    expect((await screen.findByRole("alert")).textContent).toBe(MENSAJES_CORREO.ya_registrado);
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("Crear cuenta con una contraseña de menos de 8 caracteres no llama a Supabase y marca el campo", async () => {
    const { supabase } = abrir();
    await llenarCorreo("Crear cuenta", "ana@ejemplo.test", "corta1");
    enviarFormulario();

    expect((await screen.findByRole("alert")).textContent).toBe("La contraseña debe tener al menos 8 caracteres.");
    expect(supabase.auth.signUp).not.toHaveBeenCalled();
    const clave = screen.getByLabelText("Contraseña");
    expect(clave.getAttribute("aria-invalid")).toBe("true");
    expect(clave.getAttribute("aria-describedby")).toContain(screen.getByRole("alert").id);
  });

  it("traduce contraseña débil, límite de envíos y error de red", () => {
    expect(motivoDeError(errorAuth("weak_password", 422, "Password should be at least 6 characters."))).toBe("clave_debil");
    expect(motivoDeError(errorAuth("over_email_send_rate_limit", 429, "email rate limit exceeded"))).toBe("limite");
    expect(motivoDeError(Object.assign(new Error("Failed to fetch"), { name: "AuthRetryableFetchError", status: 0 }))).toBe("red");
    expect(motivoDeError(new TypeError("Failed to fetch"))).toBe("red");
    expect(MENSAJES_CORREO.limite).toBe("Demasiados intentos; espera unos minutos.");
  });

  it("en modo mocks (fuente simulada) entrar y crear cuenta salen bien y abren la sesión de usuario", async () => {
    const datos = new Map<string, string>();
    const almacen = { getItem: (k: string) => datos.get(k) ?? null, setItem: (k: string, v: string) => void datos.set(k, v), removeItem: (k: string) => void datos.delete(k) } as unknown as Storage;
    const simulada = fuenteSimulada(() => almacen);
    expect(await simulada.crearCuenta?.("nuevo@ejemplo.test", "clave-larga-1")).toEqual({ conSesion: true });
    expect((await simulada.leer())?.token).toBe(TOKEN_SIMULADO.usuario);
    await simulada.cerrar();
    await simulada.entrarConCorreo?.("ana@ejemplo.test", "clave");
    expect((await simulada.leer())?.token).toBe(TOKEN_SIMULADO.usuario);
  });
});

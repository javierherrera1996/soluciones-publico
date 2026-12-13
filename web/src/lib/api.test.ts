import { describe, expect, it, vi } from "vitest";
import noAutenticado from "../../../contratos/ejemplos/error.no_autenticado.json";
import noDisponible from "../../../contratos/ejemplos/error.no_disponible.json";
import sinPermiso from "../../../contratos/ejemplos/error.sin_permiso.json";
import { convertirError, crearClienteApi, ErrorApi, esCuerpoError, MENSAJE_INESPERADO } from "./api";

describe("convertirError", () => {
  it("usa el cuerpo del contrato tal cual", () => {
    const e = convertirError(403, sinPermiso);
    expect(e).toBeInstanceOf(ErrorApi);
    expect(e).toBeInstanceOf(Error);
    expect(e.codigo).toBe("SIN_PERMISO");
    expect(e.message).toBe("Tu rol no permite hacer esto.");
    expect(e.reintentable).toBe(false);
    expect(e.estado).toBe(403);
  });

  it("respeta reintentable del servidor", () => {
    const cuerpo = { error: { codigo: "LLM_NO_DISPONIBLE", mensaje: "El ciudadano no respondió.", reintentable: true } };
    const e = convertirError(503, cuerpo);
    expect(e.codigo).toBe("LLM_NO_DISPONIBLE");
    expect(e.reintentable).toBe(true);
  });

  it("reconoce NO_DISPONIBLE como error reintentable", () => {
    expect(esCuerpoError(noDisponible)).toBe(true);
    const e = convertirError(503, noDisponible);
    expect(e.codigo).toBe("NO_DISPONIBLE");
    expect(e.message).toBe(noDisponible.error.mensaje);
    expect(e.reintentable).toBe(true);
    expect(e.estado).toBe(503);
  });

  it("traduce por estado HTTP cuando el cuerpo no sigue el contrato", () => {
    const e = convertirError(404, { detail: "Not Found" });
    expect(e.codigo).toBe("NO_ENCONTRADO");
    expect(e.message).toBe("No encontramos lo que buscas.");
    expect(convertirError(401, null).codigo).toBe("NO_AUTENTICADO");
    expect(convertirError(429, "").reintentable).toBe(true);
  });

  it("marca como inesperado lo demás; reintentable solo si es 5xx", () => {
    const caida = convertirError(502, "<html>Bad gateway</html>");
    expect(caida.codigo).toBe("INESPERADO");
    expect(caida.message).toBe(MENSAJE_INESPERADO);
    expect(caida.reintentable).toBe(true);
    expect(convertirError(418, null).reintentable).toBe(false);
  });

  it("no acepta códigos fuera del contrato", () => {
    const raro = { error: { codigo: "OTRO", mensaje: "x", reintentable: false } };
    expect(esCuerpoError(raro)).toBe(false);
    expect(esCuerpoError(noAutenticado)).toBe(true);
    expect(convertirError(400, raro).codigo).toBe("INESPERADO");
  });
});

function respuesta(estado: number, cuerpo: unknown): Response {
  return new Response(cuerpo === undefined ? null : JSON.stringify(cuerpo), {
    status: estado,
    headers: { "Content-Type": "application/json" },
  });
}

describe("crearClienteApi", () => {
  it("agrega el token de la sesión y une la URL base", async () => {
    const fetchFalso = vi.fn(async () => respuesta(200, { estado: "ok", db: true }));
    const api = crearClienteApi({ baseUrl: "https://api.ejemplo.test/", obtenerToken: async () => "tok-1", fetch: fetchFalso });

    await expect(api.get("/salud")).resolves.toEqual({ estado: "ok", db: true });
    const [url, init] = fetchFalso.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("https://api.ejemplo.test/salud");
    expect((init.headers as Record<string, string>).Authorization).toBe("Bearer tok-1");
    expect(init.method).toBe("GET");
  });

  it("no manda Authorization sin sesión y serializa el cuerpo", async () => {
    const fetchFalso = vi.fn(async () => respuesta(200, { access_token: "a", refresh_token: "b" }));
    const api = crearClienteApi({ baseUrl: "", obtenerToken: async () => null, fetch: fetchFalso });

    await api.post("/v1/demo/sesion", { rol: "usuario" });
    const [, init] = fetchFalso.mock.calls[0] as unknown as [string, RequestInit];
    const cabeceras = init.headers as Record<string, string>;
    expect(cabeceras.Authorization).toBeUndefined();
    expect(cabeceras["Content-Type"]).toBe("application/json");
    expect(init.body).toBe('{"rol":"usuario"}');
  });

  it("convierte la respuesta de error del contrato en ErrorApi", async () => {
    const api = crearClienteApi({
      baseUrl: "",
      obtenerToken: async () => "vencido",
      fetch: async () => respuesta(401, noAutenticado),
    });
    const error = await api.get("/v1/yo").catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ErrorApi);
    expect(error).toMatchObject({ codigo: "NO_AUTENTICADO", estado: 401, reintentable: false });
    expect((error as ErrorApi).message).toBe(noAutenticado.error.mensaje);
  });

  it("convierte una falla de red en SIN_CONEXION reintentable", async () => {
    const api = crearClienteApi({
      baseUrl: "",
      obtenerToken: async () => null,
      fetch: async () => {
        throw new TypeError("Failed to fetch");
      },
    });
    await expect(api.get("/salud")).rejects.toMatchObject({ codigo: "SIN_CONEXION", estado: 0, reintentable: true });
  });

  it("acepta respuestas vacías", async () => {
    const api = crearClienteApi({ baseUrl: "", obtenerToken: async () => null, fetch: async () => new Response(null, { status: 204 }) });
    await expect(api.patch("/v1/algo", {})).resolves.toBeNull();
  });
});

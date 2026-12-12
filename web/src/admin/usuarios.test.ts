import { describe, expect, it } from "vitest";
import sinPermiso from "../../../contratos/ejemplos/error.sin_permiso.json";
import { convertirError, ErrorApi, MENSAJE_INESPERADO } from "../lib/api";
import { MENSAJE_DEMO, mensajeErrorCambioRol, rutaUsuarios } from "./usuarios";

describe("rutaUsuarios", () => {
  it("no manda filtros vacíos", () => {
    expect(rutaUsuarios({ rol: null, q: "" })).toBe("/v1/admin/usuarios");
    expect(rutaUsuarios({ rol: null, q: "   " })).toBe("/v1/admin/usuarios");
  });

  it("manda rol y q, sin espacios de sobra y codificados", () => {
    expect(rutaUsuarios({ rol: "admin", q: " Laura " })).toBe("/v1/admin/usuarios?rol=admin&q=Laura");
    expect(rutaUsuarios({ rol: "usuario", q: "gómez&co" })).toBe("/v1/admin/usuarios?rol=usuario&q=g%C3%B3mez%26co");
  });

  it("corta la búsqueda a 100 caracteres, el máximo de la API", () => {
    const ruta = rutaUsuarios({ rol: null, q: "a".repeat(150) });
    expect(new URL(ruta, "https://x.test").searchParams.get("q")).toHaveLength(100);
  });
});

describe("mensajeErrorCambioRol", () => {
  it("usa el mensaje de la API cuando trae uno propio", () => {
    const demo = convertirError(403, { error: { codigo: "SIN_PERMISO", mensaje: MENSAJE_DEMO, reintentable: false } });
    expect(mensajeErrorCambioRol(demo, true)).toBe(MENSAJE_DEMO);
    const propio = convertirError(403, { error: { codigo: "SIN_PERMISO", mensaje: "No puedes cambiar tu propio rol.", reintentable: false } });
    expect(mensajeErrorCambioRol(propio, false)).toBe("No puedes cambiar tu propio rol.");
  });

  it("con el mensaje genérico, explica el caso de la cuenta demo", () => {
    expect(mensajeErrorCambioRol(convertirError(403, sinPermiso), true)).toBe(MENSAJE_DEMO);
    expect(mensajeErrorCambioRol(convertirError(403, { detail: "Forbidden" }), true)).toBe(MENSAJE_DEMO);
    expect(mensajeErrorCambioRol(convertirError(403, null), false)).toBe("Tu rol no permite cambiar el rol de esta persona.");
  });

  it("explica NO_ENCONTRADO y deja tal cual los demás errores", () => {
    expect(mensajeErrorCambioRol(convertirError(404, null), false)).toBe("No encontramos a esta persona. Ya actualizamos la lista.");
    const sinRed = new ErrorApi("SIN_CONEXION", "No pudimos conectarnos.", true, 0);
    expect(mensajeErrorCambioRol(sinRed, false)).toBe("No pudimos conectarnos.");
    expect(mensajeErrorCambioRol(new TypeError("x"), false)).toBe(MENSAJE_INESPERADO);
  });
});

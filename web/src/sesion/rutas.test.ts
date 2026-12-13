import { describe, expect, it } from "vitest";
import { destinoGuarda, NAVEGACION, rutaInicial } from "./rutas";

describe("rutaInicial", () => {
  it("manda a /ingresar a quien no ha entrado", () => {
    expect(rutaInicial(null)).toBe("/ingresar");
  });

  it("manda al usuario a la sesión de hoy", () => {
    expect(rutaInicial({ rol: "usuario" })).toBe("/sesion");
  });

  it("manda al admin a /panel", () => {
    expect(rutaInicial({ rol: "admin" })).toBe("/panel");
  });
});

describe("destinoGuarda", () => {
  it("deja pasar a cada rol por sus rutas", () => {
    expect(destinoGuarda({ rol: "usuario" }, "usuario")).toBeNull();
    expect(destinoGuarda({ rol: "admin" }, "admin")).toBeNull();
  });

  it("devuelve al usuario a /sesion si abre una ruta de admin", () => {
    expect(destinoGuarda({ rol: "usuario" }, "admin")).toBe("/sesion");
  });

  it("devuelve al admin a /panel si abre una ruta de usuario", () => {
    expect(destinoGuarda({ rol: "admin" }, "usuario")).toBe("/panel");
  });

  it("manda a /ingresar a quien no ha entrado", () => {
    expect(destinoGuarda(null, "usuario")).toBe("/ingresar");
    expect(destinoGuarda(null, "admin")).toBe("/ingresar");
  });
});

describe("NAVEGACION", () => {
  it("tiene las pestañas de cada rol (SPEC §15); la del usuario empieza por la sesión de hoy", () => {
    expect(NAVEGACION.usuario.map((e) => e.etiqueta)).toEqual(["Hoy", "Inicio", "Progreso", "Liga", "Perfil"]);
    expect(NAVEGACION.usuario.map((e) => e.ruta)).toEqual(["/sesion", "/inicio", "/progreso", "/liga", "/perfil"]);
    expect(NAVEGACION.admin.map((e) => e.etiqueta)).toEqual(["Panel", "Usuarios", "Casos"]);
  });
});

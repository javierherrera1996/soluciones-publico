import { describe, expect, it } from "vitest";
import { destinoGuarda, NAVEGACION, rutaInicial } from "./rutas";

describe("rutaInicial", () => {
  it("manda a /ingresar a quien no ha entrado", () => {
    expect(rutaInicial(null)).toBe("/ingresar");
  });

  it("manda al usuario a /inicio", () => {
    expect(rutaInicial({ rol: "usuario" })).toBe("/inicio");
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

  it("devuelve al usuario a /inicio si abre una ruta de admin", () => {
    expect(destinoGuarda({ rol: "usuario" }, "admin")).toBe("/inicio");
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
  it("tiene las tres pestañas de cada rol (SPEC §15)", () => {
    expect(NAVEGACION.usuario.map((e) => e.etiqueta)).toEqual(["Inicio", "Liga", "Perfil"]);
    expect(NAVEGACION.admin.map((e) => e.etiqueta)).toEqual(["Panel", "Usuarios", "Casos"]);
  });
});

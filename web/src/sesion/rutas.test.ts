import { describe, expect, it } from "vitest";
import { destinoGuarda, enlaceActivo, NAVEGACION, rutaInicial } from "./rutas";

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
    expect(NAVEGACION.usuario.map((e) => e.etiqueta)).toEqual(["Hoy", "Practicar", "Progreso", "Pregúntale", "Perfil"]);
    expect(NAVEGACION.usuario.map((e) => e.ruta)).toEqual(["/sesion", "/jugar", "/progreso", "/chat", "/perfil"]);
    expect(NAVEGACION.admin.map((e) => e.etiqueta)).toEqual(["Panel", "Usuarios", "Casos"]);
  });
});

describe("enlaceActivo", () => {
  const [hoy, practicar, progreso] = NAVEGACION.usuario;
  it("agrupa las rutas viejas en su destino", () => {
    expect(enlaceActivo(practicar, "/confianza")).toBe(true);
    expect(enlaceActivo(practicar, "/jugar/la-fila")).toBe(true);
    expect(enlaceActivo(progreso, "/liga")).toBe(true);
    expect(enlaceActivo(progreso, "/credenciales")).toBe(true);
    expect(enlaceActivo(hoy, "/progreso")).toBe(false);
  });

  it("un juego de la sesión de hoy deja activo Hoy, no Practicar", () => {
    expect(enlaceActivo(hoy, "/jugar/pregunta", "?momento=reto")).toBe(true);
    expect(enlaceActivo(practicar, "/jugar/pregunta", "?momento=reto")).toBe(false);
  });
});

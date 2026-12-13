import { describe, expect, it } from "vitest";
import { iniciales, nombreDePila } from "./nombres";

describe("nombreDePila", () => {
  it("toma la primera palabra del nombre", () => {
    expect(nombreDePila("Laura Gómez")).toBe("Laura");
    expect(nombreDePila("  Marta   Ruiz ")).toBe("Marta");
  });

  it("sin nombre usa el correo", () => {
    expect(nombreDePila(null, "laura.gomez@ejemplo.test")).toBe("laura.gomez");
  });
});

describe("iniciales", () => {
  it("con 1 palabra usa sus 2 primeras letras", () => {
    expect(iniciales("Marta")).toBe("MA");
    expect(iniciales("  ángela ")).toBe("ÁN");
  });

  it("con 2 palabras usa la primera letra de cada una", () => {
    expect(iniciales("Laura Gómez")).toBe("LG");
  });

  it("con 3 palabras usa la 1 y la 2", () => {
    expect(iniciales("ana ruiz pérez")).toBe("AR");
    expect(iniciales("Laura Gómez Díaz")).toBe("LG");
  });

  it("con 4 o más palabras usa el primer nombre y el primer apellido (1 y 3)", () => {
    expect(iniciales("Javier Andrés Herrera Bernal")).toBe("JH");
    expect(iniciales("Javier Andres Herrera B")).toBe("JH");
    expect(iniciales("María José Pérez Gómez Rojas")).toBe("MP");
  });

  it("no cuenta las partículas como nombre ni apellido", () => {
    expect(iniciales("Juan de la Cruz")).toBe("JC");
    expect(iniciales("María de los Ángeles Pérez Gómez")).toBe("MP");
  });

  it("sin nombre usa la primera letra del correo", () => {
    expect(iniciales(null, "marta.ruiz@ejemplo.test")).toBe("M");
    expect(iniciales("   ", "laura@ejemplo.test")).toBe("L");
    expect(iniciales(null)).toBe("?");
  });
});

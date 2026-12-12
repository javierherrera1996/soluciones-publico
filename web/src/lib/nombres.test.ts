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
  it("usa la primera y la última palabra", () => {
    expect(iniciales("Laura Gómez")).toBe("LG");
    expect(iniciales("ana maría ruiz")).toBe("AR");
    expect(iniciales("Marta")).toBe("M");
  });

  it("sin nombre usa la primera letra del correo", () => {
    expect(iniciales(null, "marta.ruiz@ejemplo.test")).toBe("M");
    expect(iniciales(null)).toBe("?");
  });
});

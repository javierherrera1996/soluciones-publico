import { describe, expect, it } from "vitest";
import { leerFecha, plural, textoRacha, textoUltimaPractica } from "./formato";

const hoy = new Date(2026, 11, 12, 15, 30);

describe("textoUltimaPractica", () => {
  it("dice «Nunca» si no ha practicado", () => {
    expect(textoUltimaPractica(null, hoy)).toBe("Nunca");
  });

  it("usa Hoy, Ayer y Hace N días en la última semana", () => {
    expect(textoUltimaPractica("2026-12-12", hoy)).toBe("Hoy");
    expect(textoUltimaPractica("2026-12-11", hoy)).toBe("Ayer");
    expect(textoUltimaPractica("2026-12-09", hoy)).toBe("Hace 3 días");
    expect(textoUltimaPractica("2026-12-06", hoy)).toBe("Hace 6 días");
  });

  it("desde una semana muestra la fecha, y el año solo si es otro", () => {
    const formato = (fecha: Date, opciones: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat("es-CO", opciones).format(fecha);
    expect(textoUltimaPractica("2026-12-03", hoy)).toBe(formato(new Date(2026, 11, 3), { day: "numeric", month: "short" }));
    expect(textoUltimaPractica("2026-12-03", hoy)).toMatch(/^3 de dic/);
    expect(textoUltimaPractica("2025-11-20", hoy)).toBe(
      formato(new Date(2025, 10, 20), { day: "numeric", month: "short", year: "numeric" }),
    );
  });

  it("no corre el día por la zona horaria ni se rompe con fechas raras", () => {
    expect(leerFecha("2026-12-12")?.getDate()).toBe(12);
    expect(leerFecha("2026-02-30")).toBeNull();
    expect(textoUltimaPractica("ayer", hoy)).toBe("ayer");
    expect(textoUltimaPractica("2026-12-13", hoy)).toBe("Hoy");
  });
});

describe("textoRacha y plural", () => {
  it("escribe la racha en días; null queda para el guion", () => {
    expect(textoRacha(12)).toBe("12 días");
    expect(textoRacha(1)).toBe("1 día");
    expect(textoRacha(0)).toBe("0 días");
    expect(textoRacha(null)).toBeNull();
  });

  it("pone el plural según la cantidad", () => {
    expect(plural(1, "persona", "personas")).toBe("1 persona");
    expect(plural(3, "persona", "personas")).toBe("3 personas");
  });
});

import { describe, expect, it } from "vitest";
import { esRutaInterna, etiquetaHora, haceCuanto, HORAS, textoGlobo } from "./formato";

describe("formato de los avisos", () => {
  const ahora = new Date("2026-12-12T19:00:00-05:00");

  it("dice hace cuánto llegó cada aviso", () => {
    expect(haceCuanto("2026-12-12T18:59:30-05:00", ahora)).toBe("ahora");
    expect(haceCuanto("2026-12-12T18:55:00-05:00", ahora)).toBe("hace 5 min");
    expect(haceCuanto("2026-12-12T16:00:00-05:00", ahora)).toBe("hace 3 h");
    expect(haceCuanto("2026-12-11T08:00:00-05:00", ahora)).toBe("ayer");
    expect(haceCuanto("2026-12-01T08:00:00-05:00", ahora)).toMatch(/^\d{1,2} (nov|dic)\.$/);
    expect(haceCuanto("no es una fecha", ahora)).toBe("");
  });

  it("nombra las 24 horas como en Colombia", () => {
    expect(HORAS).toHaveLength(24);
    expect(etiquetaHora(0)).toBe("12:00 a. m. (medianoche)");
    expect(etiquetaHora(7)).toBe("7:00 a. m.");
    expect(etiquetaHora(12)).toBe("12:00 p. m. (mediodía)");
    expect(etiquetaHora(18)).toBe("6:00 p. m.");
    expect(etiquetaHora(23)).toBe("11:00 p. m.");
  });

  it("el globo no pasa de 9+", () => {
    expect(textoGlobo(1)).toBe("1");
    expect(textoGlobo(9)).toBe("9");
    expect(textoGlobo(10)).toBe("9+");
  });

  it("solo abre rutas internas, como el contrato", () => {
    expect(esRutaInterna("/inicio")).toBe(true);
    expect(esRutaInterna("/")).toBe(true);
    expect(esRutaInterna("//otro.ejemplo.test")).toBe(false);
    expect(esRutaInterna("/\\otro.ejemplo.test")).toBe(false);
    expect(esRutaInterna("https://otro.ejemplo.test")).toBe(false);
    expect(esRutaInterna("inicio")).toBe(false);
    expect(esRutaInterna(null)).toBe(false);
  });
});

import { describe, expect, it } from "vitest";
import { EJEMPLOS, historialParaEnviar, MAX_TEXTO, referenciaCita } from "./chat";

describe("historialParaEnviar", () => {
  it("manda como mucho los últimos 10 mensajes, sin las citas", () => {
    const mensajes = Array.from({ length: 13 }, (_, i) => ({
      rol: i % 2 === 0 ? ("usuario" as const) : ("asistente" as const),
      texto: `m${i}`,
      citas: [],
    }));
    const enviados = historialParaEnviar(mensajes);
    expect(enviados).toHaveLength(10);
    expect(enviados[9]).toEqual({ rol: "usuario", texto: "m12" });
    expect(enviados[0]).toEqual({ rol: "asistente", texto: "m3" });
  });

  it("recorta las respuestas largas a 1.000 caracteres", () => {
    const [m] = historialParaEnviar([{ rol: "asistente", texto: "a".repeat(1500) }]);
    expect(m.texto).toHaveLength(MAX_TEXTO);
  });
});

describe("ejemplos y citas", () => {
  it("trae un ejemplo por dimensión", () => {
    expect(EJEMPLOS.map((e) => e.dimension)).toEqual(["Técnico", "Socioemocional", "Estratégico"]);
  });

  it("cita con capítulo y página", () => {
    expect(referenciaCita("III", 31)).toBe("Manual de Servicio a la Ciudadanía, capítulo III, página 31");
  });
});

import { describe, expect, it } from "vitest";
import caso from "../../../contratos/ejemplos/caso.json";
import estadoJuego from "../../../contratos/ejemplos/estado_juego.json";
import respuestaCreada from "../../../contratos/ejemplos/respuesta_creada.json";
import nuevaRespuesta from "../../../contratos/schemas/nueva_respuesta.schema.json";
import { ErrorApi } from "../lib/api";
import { comprobarCaso, comprobarEstadoJuego, comprobarRespuestaCreada, MAX_RESPUESTA, validarRespuesta } from "./validar";

describe("validarRespuesta", () => {
  it("usa el máximo del contrato nueva_respuesta", () => {
    expect(MAX_RESPUESTA).toBe(nuevaRespuesta.properties.texto.maxLength);
  });

  it("no deja enviar una respuesta vacía o solo con espacios", () => {
    expect(validarRespuesta("")).toBe("Escribe tu respuesta antes de enviarla.");
    expect(validarRespuesta(" \n\t ")).toBe("Escribe tu respuesta antes de enviarla.");
  });

  it("no deja pasar del máximo, sin contar los espacios de los bordes", () => {
    expect(validarRespuesta("a".repeat(MAX_RESPUESTA))).toBeNull();
    expect(validarRespuesta(`  ${"a".repeat(MAX_RESPUESTA)}  `)).toBeNull();
    expect(validarRespuesta("a".repeat(MAX_RESPUESTA + 1))).toBe("Tu respuesta tiene 2001 caracteres. El máximo es 2000.");
  });
});

describe("lo que llega de la API", () => {
  it("acepta los ejemplos de los contratos", () => {
    expect(comprobarCaso(caso)).toEqual(caso);
    expect(comprobarEstadoJuego(estadoJuego)).toEqual(estadoJuego);
    expect(comprobarRespuestaCreada(respuestaCreada)).toEqual(respuestaCreada);
  });

  it("convierte lo que no cumple el contrato en un ErrorApi INESPERADO", () => {
    const fuera = [
      () => comprobarCaso({ ...caso, enunciado: "" }),
      () => comprobarEstadoJuego({ ...estadoJuego, racha: "12" }),
      () => comprobarEstadoJuego({ ...estadoJuego, meta_diaria: 0 }),
      () => comprobarRespuestaCreada({ ...respuestaCreada, rubrica: { criterios: [] } }),
      () => comprobarRespuestaCreada({ ...respuestaCreada, rubrica: { criterios: [{ id: "plazo", nombre: "Plazo", anclas: { "0": "x" } }] } }),
      () => comprobarRespuestaCreada(null),
    ];
    for (const comprobar of fuera) {
      expect(comprobar).toThrow(ErrorApi);
      try {
        comprobar();
      } catch (e) {
        expect(e).toMatchObject({ codigo: "INESPERADO", reintentable: true });
      }
    }
  });
});

import { describe, expect, it } from "vitest";
import nuevaEjemplo from "../../../contratos/ejemplos/nueva_pregunta.json";
import semilla from "../../../contratos/ejemplos/pregunta_admin.json";
import { rutaPreguntas } from "./consultas";
import { cambioDe, conTipo, fuenteParaApi, fuenteVacia, nuevaPregunta, revisar, valoresDe, valoresVacios } from "./formulario";
import type { PreguntaAdmin } from "./tipos";

const SEMILLA = semilla as PreguntaAdmin;

describe("formulario de preguntas", () => {
  it("sin tocar nada no hay cambio, aunque las fuentes traigan los campos en otro orden", () => {
    const desordenada = { ...SEMILLA, fuentes: SEMILLA.fuentes.map((f) => Object.fromEntries(Object.entries(f).reverse())) };
    expect(cambioDe(desordenada as PreguntaAdmin, valoresDe(SEMILLA))).toBeNull();
  });

  it("manda solo lo que cambió y, si cambian las opciones, también su tipo y su correcta", () => {
    const valores = valoresDe(SEMILLA);
    expect(cambioDe(SEMILLA, { ...valores, enunciado: "  Otra pregunta  " })).toEqual({ enunciado: "Otra pregunta" });
    expect(cambioDe(SEMILLA, { ...valores, habilidad: "" })).toEqual({ habilidad: null });
    const vf = conTipo(valores, "verdadero_falso");
    expect(cambioDe(SEMILLA, vf)).toEqual({ tipo: "verdadero_falso", opciones: ["Verdadero", "Falso"], correcta: 0 });
  });

  it("la fuente conserva los campos que no se editan y solo la de documento lleva documento_id", () => {
    const [fuente] = valoresDe(SEMILLA).fuentes;
    expect(fuenteParaApi(fuente)).toEqual(SEMILLA.fuentes[0]);
    expect(fuenteParaApi({ ...fuenteVacia("otra"), referencia: " Guía ", documento_id: "x" })).toEqual({ tipo: "otra", referencia: "Guía" });
    expect(
      fuenteParaApi({ ...fuenteVacia("documento"), referencia: "Circular", texto: "Cita", documento_id: " 4D5E6F70-8192-4A3B-9C4D-5E6F7A8B9C0D " }),
    ).toEqual({ tipo: "documento", referencia: "Circular", texto: "Cita", documento_id: "4d5e6f70-8192-4a3b-9c4d-5e6f7a8b9c0d" });
  });

  it("revisa lo básico antes de mandar", () => {
    expect(Object.keys(revisar(valoresVacios(), true))).toEqual([
      "enunciado",
      "habilidad",
      "opcion-0",
      "opcion-1",
      "opcion-2",
      "opcion-3",
      "explicacion",
      "fuente-0-referencia",
      "fuente-0-texto",
    ]);
    const valores = valoresDe(SEMILLA);
    expect(revisar(valores)).toEqual({});
    // La habilidad se pide al crear y al aprobar; un borrador que ya existe puede seguir sin ella (migración 0009).
    expect(revisar({ ...valores, habilidad: "" }).habilidad).toMatch(/Elige la habilidad/);
    expect(revisar({ ...valores, habilidad: "", estado: "borrador" })).toEqual({});
    expect(revisar({ ...valores, habilidad: "", estado: "borrador" }, true).habilidad).toMatch(/Elige la habilidad/);
    expect(revisar({ ...valores, opciones: ["a", "A ", "b", "c"] }).opciones).toBe("Hay dos opciones iguales.");
    expect(revisar({ ...valores, curso: "Curso Alterado" }).curso).toMatch(/minúsculas/);
    expect(revisar({ ...valores, fuentes: [] }).fuentes).toMatch(/sin fuente no entra/);
    const documento = { ...fuenteVacia("documento"), referencia: "Circular", texto: "Cita", documento_id: "no-es-un-id" };
    expect(revisar({ ...valores, fuentes: [documento] })).toEqual({ "fuente-0-documento": expect.stringMatching(/id del documento/) });
  });

  it("arma la nueva pregunta como el contrato", () => {
    const valores = valoresDe({ ...SEMILLA, ...nuevaEjemplo } as PreguntaAdmin);
    expect(nuevaPregunta({ ...valores, estado: "aprobada" })).toEqual({ ...nuevaEjemplo, estado: "aprobada" });
  });

  it("la ruta solo lleva los filtros que hay", () => {
    expect(rutaPreguntas({ estado: null, origen: null, q: "  " })).toBe("/v1/admin/preguntas");
    expect(rutaPreguntas({ estado: "borrador", origen: "ia", q: " circular " })).toBe("/v1/admin/preguntas?estado=borrador&origen=ia&q=circular");
  });
});

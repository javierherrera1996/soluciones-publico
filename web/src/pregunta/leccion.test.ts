import { describe, expect, it } from "vitest";
import preguntaImagen from "../../../contratos/ejemplos/pregunta.imagen.json";
import preguntaEjemplo from "../../../contratos/ejemplos/pregunta.json";
import preguntaVf from "../../../contratos/ejemplos/pregunta.verdadero_falso.json";
import type { Pregunta, ResultadoPregunta } from "../juegos/tipos";
import {
  avanceLeccion,
  calificarRepaso,
  crearLeccion,
  estiloPregunta,
  indiceVerdaderoFalso,
  marcarSinMas,
  MAX_VUELTAS,
  mensajeRacha,
  registrarNueva,
  registrarRepaso,
  siguientePaso,
  tamanoLeccion,
} from "./leccion";

const pregunta = (id: string): Pregunta => ({ id, tipo: "opcion_multiple", enunciado: `¿${id}?`, opciones: ["A", "B", "C", "D"] });
const bien: ResultadoPregunta = { correcta: true, indice_correcto: 2, explicacion: "Así es.", fuentes: [] };
const mal: ResultadoPregunta = { correcta: false, indice_correcto: 2, explicacion: "Era la C.", fuentes: [] };

describe("estilo de la pregunta", () => {
  it("verdadero o falso, imagen, chat y caso corto", () => {
    expect(estiloPregunta(preguntaVf as Pregunta)).toBe("verdadero_falso");
    expect(estiloPregunta(preguntaImagen as Pregunta)).toBe("imagen");
    // Opciones entre comillas rectas ("…").
    expect(estiloPregunta(preguntaEjemplo as Pregunta)).toBe("chat");
    // Opciones entre comillas latinas («…»).
    expect(estiloPregunta({ tipo: "opcion_multiple", opciones: ["«Buenos días.»", "«¿Sí?»"] })).toBe("chat");
    // Basta con que una opción no sea una frase entre comillas para que sea un caso corto.
    expect(estiloPregunta({ tipo: "opcion_multiple", opciones: ["«Buenos días.»", "Nada"] })).toBe("caso");
    expect(estiloPregunta(pregunta("x"))).toBe("caso");
  });

  it("encuentra Verdadero y Falso por el texto", () => {
    expect(indiceVerdaderoFalso(["Verdadero", "Falso"], true)).toBe(0);
    expect(indiceVerdaderoFalso(["Falso", "Verdadero"], true)).toBe(1);
    expect(indiceVerdaderoFalso(["Falso", "Verdadero"], false)).toBe(0);
    expect(indiceVerdaderoFalso(["Sí", "No"], false)).toBe(1);
  });
});

describe("lección", () => {
  it("tiene 3 preguntas en el calentamiento y 5 en lo demás", () => {
    expect(tamanoLeccion("calentamiento")).toBe(3);
    expect(tamanoLeccion("reto")).toBe(5);
    expect(tamanoLeccion(null)).toBe(5);
  });

  it("las falladas vuelven al final y se califican en el front", () => {
    let e = crearLeccion(3);
    expect(siguientePaso(e)).toEqual({ tipo: "nueva", numero: 0 });
    e = registrarNueva(e, pregunta("p1"), mal);
    e = registrarNueva(e, pregunta("p2"), bien);
    expect(siguientePaso(e)).toEqual({ tipo: "nueva", numero: 2 });
    e = registrarNueva(e, pregunta("p3"), mal);
    expect(e.respondidas).toEqual(["p1", "p2", "p3"]);
    expect(e.aciertosPrimera).toBe(1);

    const paso = siguientePaso(e);
    expect(paso.tipo).toBe("repaso");
    if (paso.tipo !== "repaso") return;
    expect(paso.repaso.pregunta.id).toBe("p1");
    expect(calificarRepaso(paso.repaso, 2)).toBe(true);
    expect(calificarRepaso(paso.repaso, 0)).toBe(false);

    e = registrarRepaso(e, true);
    const siguiente = siguientePaso(e);
    expect(siguiente.tipo === "repaso" && siguiente.repaso.pregunta.id).toBe("p3");
    e = registrarRepaso(e, true);
    expect(siguientePaso(e)).toEqual({ tipo: "fin" });
    // Los repasos no cambian los aciertos a la primera ni las respondidas.
    expect(e.aciertosPrimera).toBe(1);
    expect(e.respondidas).toEqual(["p1", "p2", "p3"]);
  });

  it("una fallada de nuevo vuelve al final, hasta MAX_VUELTAS", () => {
    let e = registrarNueva(registrarNueva(crearLeccion(2), pregunta("p1"), mal), pregunta("p2"), mal);
    e = registrarRepaso(e, false);
    expect(e.cola.map((r) => r.pregunta.id)).toEqual(["p2", "p1"]);
    for (let i = 0; i < MAX_VUELTAS * 2; i++) e = registrarRepaso(e, false);
    expect(siguientePaso(e)).toEqual({ tipo: "fin" });
  });

  it("cuenta la racha y avisa en 3, 5 y cada 5", () => {
    let e = crearLeccion(5);
    e = registrarNueva(e, pregunta("p1"), bien);
    e = registrarNueva(e, pregunta("p2"), bien);
    expect(e.racha).toBe(2);
    e = registrarNueva(e, pregunta("p3"), bien);
    expect(mensajeRacha(e.racha)).toBe("¡3 seguidas!");
    e = registrarNueva(e, pregunta("p4"), mal);
    expect(e.racha).toBe(0);
    expect(e.mejorRacha).toBe(3);
    expect([1, 2, 4, 6, 7].map(mensajeRacha)).toEqual([null, null, null, null, null]);
    expect(mensajeRacha(5)).toBe("¡5 seguidas!");
    expect(mensajeRacha(10)).toBe("¡10 seguidas!");
  });

  it("sin más preguntas en la API, pasa a los repasos y termina", () => {
    let e = registrarNueva(crearLeccion(5), pregunta("p1"), mal);
    e = marcarSinMas(e);
    expect(siguientePaso(e).tipo).toBe("repaso");
    e = registrarRepaso(e, true);
    expect(siguientePaso(e)).toEqual({ tipo: "fin" });
  });

  it("el avance suma las nuevas que faltan y los repasos pendientes", () => {
    let e = crearLeccion(3);
    expect(avanceLeccion(e, 0)).toEqual({ hechas: 0, total: 3 });
    e = registrarNueva(e, pregunta("p1"), mal);
    expect(avanceLeccion(e, 1)).toEqual({ hechas: 1, total: 4 });
    e = marcarSinMas(e);
    expect(avanceLeccion(e, 1)).toEqual({ hechas: 1, total: 2 });
  });
});

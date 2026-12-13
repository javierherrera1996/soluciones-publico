import { describe, expect, it } from "vitest";
import termometroEjemplo from "../../../contratos/ejemplos/juego_termometro.json";
import {
  acotarAnimo,
  caraDeAnimo,
  citaManual,
  conHabilidad,
  leerHabilidad,
  leerMomento,
  moverPersona,
  nombreHabilidad,
  numeroDe,
  recorrerConversacion,
  textoEfecto,
  tocarPersona,
} from "./logica";
import type { Fuente, JuegoTermometro } from "./tipos";

const termometro = termometroEjemplo as JuegoTermometro;

describe("habilidades y parámetros", () => {
  it("da el nombre legible de las diez habilidades", () => {
    expect(nombreHabilidad("gestion_peticiones")).toBe("Gestión de peticiones");
    expect(nombreHabilidad("adaptacion_aprendizaje")).toBe("Adaptación al cambio y aprendizaje continuo");
    expect(nombreHabilidad("otra_cosa")).toBe("otra cosa");
  });

  it("solo acepta momentos y habilidades conocidos", () => {
    expect(leerMomento("calentamiento")).toBe("calentamiento");
    expect(leerMomento("reto")).toBe("reto");
    expect(leerMomento("almuerzo")).toBeNull();
    expect(leerMomento(null)).toBeNull();
    expect(leerHabilidad("empatia")).toBe("empatia");
    expect(leerHabilidad("<script>")).toBeNull();
    expect(conHabilidad("/v1/juegos/la_fila/siguiente", "empatia")).toBe("/v1/juegos/la_fila/siguiente?habilidad=empatia");
    expect(conHabilidad("/v1/preguntas/siguiente", null)).toBe("/v1/preguntas/siguiente");
  });
});

describe("cita del Manual", () => {
  const manual: Fuente = {
    tipo: "manual",
    referencia: "Manual V3, capítulo II, página 12",
    texto: "Informar la fecha en que su requerimiento será atendido.",
    capitulo: "II",
    pagina: 12,
  };

  it("usa la primera fuente del Manual con página y capítulo", () => {
    const otra: Fuente = { tipo: "otra", referencia: "Ley 1755 de 2015" };
    expect(citaManual([otra, manual])).toEqual({
      etiqueta: "Lo dice el Manual, p. 12, cap. II",
      cita: "Informar la fecha en que su requerimiento será atendido.",
      referencia: "Manual V3, capítulo II, página 12",
    });
  });

  it("sin página dice solo «Lo dice el Manual»; sin fuentes, nada", () => {
    expect(citaManual([{ tipo: "manual", referencia: "Manual V3" }])?.etiqueta).toBe("Lo dice el Manual");
    expect(citaManual([null, undefined])).toBeNull();
    expect(citaManual([])).toBeNull();
  });
});

describe("Termómetro", () => {
  it("acota el ánimo entre 0 y 100", () => {
    expect(acotarAnimo(-15)).toBe(0);
    expect(acotarAnimo(130)).toBe(100);
    expect(acotarAnimo(42)).toBe(42);
  });

  it("cambia la cara en 20, 40, 60 y 80", () => {
    expect(caraDeAnimo(0)).toEqual({ emoji: "😡", texto: "Muy molesto" });
    expect(caraDeAnimo(19).emoji).toBe("😡");
    expect(caraDeAnimo(20).emoji).toBe("😠");
    expect(caraDeAnimo(39).emoji).toBe("😠");
    expect(caraDeAnimo(40).emoji).toBe("😐");
    expect(caraDeAnimo(60).emoji).toBe("🙂");
    expect(caraDeAnimo(80)).toEqual({ emoji: "😊", texto: "Contento" });
    expect(caraDeAnimo(150).emoji).toBe("😊");
  });

  it("escribe el efecto con signo", () => {
    expect(textoEfecto(25)).toBe("+25");
    expect(textoEfecto(-20)).toBe("−20");
    expect(textoEfecto(0)).toBe("±0");
  });

  it("recorre el árbol del ejemplo y llega a un final", () => {
    const inicio = recorrerConversacion(termometro, []);
    expect(inicio.actual.id).toBe("t1");
    expect(inicio.animo).toBe(15);
    expect(inicio.terminada).toBe(false);

    const fin = recorrerConversacion(termometro, ["a", "c", "a"]);
    expect(fin.pasos.map((p) => p.animo)).toEqual([40, 43, 68]);
    expect(fin.terminada).toBe(true);
    expect(fin.animo).toBe(68);
  });

  it("el ánimo nunca baja de 0 en el recorrido", () => {
    const peor = recorrerConversacion(termometro, ["b"]);
    expect(peor.animo).toBe(0);
  });

  it("rechaza opciones que no están en el nodo", () => {
    expect(() => recorrerConversacion(termometro, ["z"])).toThrow();
  });
});

describe("La fila", () => {
  it("cada toque da el siguiente número y tocar de nuevo lo quita y renumera", () => {
    let orden: string[] = [];
    orden = tocarPersona(orden, "gestante");
    orden = tocarPersona(orden, "senora");
    orden = tocarPersona(orden, "joven");
    expect(orden).toEqual(["gestante", "senora", "joven"]);
    expect(numeroDe(orden, "joven")).toBe(3);
    orden = tocarPersona(orden, "gestante");
    expect(orden).toEqual(["senora", "joven"]);
    expect(numeroDe(orden, "joven")).toBe(2);
    expect(numeroDe(orden, "gestante")).toBeNull();
  });

  it("sube y baja con las flechas sin salirse de la lista", () => {
    const orden = ["a", "b", "c"];
    expect(moverPersona(orden, "b", -1)).toEqual(["b", "a", "c"]);
    expect(moverPersona(orden, "b", 1)).toEqual(["a", "c", "b"]);
    expect(moverPersona(orden, "a", -1)).toEqual(orden);
    expect(moverPersona(orden, "c", 1)).toEqual(orden);
    expect(moverPersona(orden, "x", 1)).toEqual(orden);
  });
});

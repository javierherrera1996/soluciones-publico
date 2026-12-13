import { describe, expect, it } from "vitest";
import panel from "../../../contratos/ejemplos/impacto_panel.json";
import { conSigno, fraseInvitacion, fraseItt, fraseLate, parecido, puntos, topeRedondo, valorMedida, veredicto } from "./formato";
import type { EstimacionLista, PanelImpacto } from "./tipos";

const ejemplo = panel as PanelImpacto;
const lista = (resultado: string, ronda = "semana8") =>
  ejemplo.estimaciones.find((e) => e.resultado === resultado && e.ronda === ronda) as EstimacionLista;

const coef = (valor: number, ic_bajo: number, ic_alto: number) => ({ valor, ee: 0.001, ic_bajo, ic_alto });

describe("formato del panel de impacto", () => {
  it("pasa índices de 0 a 1 a puntos de 100 con coma decimal", () => {
    expect(puntos(0.4827)).toBe("48,3");
    expect(valorMedida("prosocialidad", 0.5)).toBe("50,0");
    expect(valorMedida("practica", 32.41)).toBe("32,4 prácticas");
    expect(valorMedida("dominio", null)).toBe("Sin dato");
    expect(conSigno(3.456)).toBe("+3,5");
    expect(conSigno(-0.83)).toBe("−0,8");
    expect(conSigno(0.01)).toBe("0,0");
  });

  it("el veredicto sale del intervalo, no del valor", () => {
    expect(veredicto(coef(0.003, 0.001, 0.005))).toBe("sube");
    expect(veredicto(coef(-0.003, -0.005, -0.001))).toBe("baja");
    expect(veredicto(coef(0.003, -0.001, 0.007))).toBe("incierto");
  });

  it("en la simulación, la frase principal es el ITT y dice el efecto verdadero", () => {
    expect(fraseItt(lista("prosocialidad"), true)).toBe(
      "En la simulación, el método recupera un efecto de la invitación de +3,9 puntos de 100 en la prosocialidad (entre +1,1 y +6,7, con 95 % de confianza); el verdadero es +4,1. En el piloto mediremos este efecto con personas reales.",
    );
    expect(fraseLate(lista("dominio"), true)).toBe(
      "En quienes practican más por la invitación (LATE): +6,4 puntos por cada 10 prácticas completadas (entre +5,8 y +6,9, con 95 % de confianza; el verdadero es +6,0).",
    );
  });

  it("con datos reales, la frase va en condicional y sin verdadero", () => {
    expect(fraseItt(lista("prosocialidad"), false)).toBe(
      "Recibir la invitación subiría la prosocialidad en 3,9 puntos de 100 (entre +1,1 y +6,7, con 95 % de confianza).",
    );
    const incierto = { ...lista("confiabilidad"), itt: coef(0.01, -0.008, 0.028) };
    expect(fraseItt(incierto, false)).toBe(
      "Con estos datos no se puede afirmar que la invitación cambie la confiabilidad: el efecto estaría entre −0,8 y +2,8 puntos de 100.",
    );
    const baja = { ...lista("dominio"), itt: coef(-0.02, -0.03, -0.01) };
    expect(fraseItt(baja, false)).toBe(
      "Recibir la invitación bajaría el dominio en 2,0 puntos de 100 (entre −3,0 y −1,0, con 95 % de confianza).",
    );
    expect(fraseLate(lista("dominio"), false)).not.toContain("verdadero");
  });

  it("cuenta cuánto más practicó quien recibió la invitación", () => {
    expect(fraseInvitacion(lista("prosocialidad"))).toBe(
      "Quienes recibieron la invitación completaron 13,2 prácticas más hasta la semana 8.",
    );
    const nada = { ...lista("prosocialidad"), primera_etapa: coef(-0.5, -2, 1) };
    expect(fraseInvitacion(nada)).toBe("Quienes recibieron la invitación no practicaron más que los demás hasta la semana 8.");
  });

  it("muestra la similitud de los gemelos como parecido de 0 a 100 %", () => {
    expect(parecido(0.97)).toEqual({ porcentaje: "99 %", texto: "Muy parecidos" });
    expect(parecido(0.33)).toEqual({ porcentaje: "67 %", texto: "Parecidos" });
    expect(parecido(0.15)).toEqual({ porcentaje: "57 %", texto: "Algo parecidos" });
    expect(parecido(-0.65).texto).toBe("Poco parecidos: no hay un gemelo claro");
  });

  it("redondea el tope de los ejes", () => {
    expect(topeRedondo(48.3)).toBe(50);
    expect(topeRedondo(9)).toBe(10);
    expect(topeRedondo(21)).toBe(25);
    expect(topeRedondo(0)).toBe(1);
  });
});

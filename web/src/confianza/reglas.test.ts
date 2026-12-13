// Las reglas del front dan los mismos números que api/app/confianza/juegos.py (mismos casos que test_confianza_juegos.py).
import { describe, expect, it } from "vitest";
import resultados from "../../../contratos/ejemplos/confianza_resultados.json";
import {
  RECIBIDOS,
  explicar,
  fechaLarga,
  fichas,
  pagoBienes,
  pagoConfianza,
  pagoDictador,
  pagoUltimatum,
  tablaCompleta,
  tablaProporcional,
} from "./reglas";
import type { DetallePorJuego, JuegoConfianza } from "./tipos";

describe("reglas de los juegos de confianza", () => {
  it("dictador: lo que no das más lo que te dan", () => {
    const [ganadas, detalle] = pagoDictador({ da: 3 }, { da: 2 });
    expect(ganadas).toBe(9);
    expect(detalle).toEqual({ como_quien_da: { diste: 3, te_quedaste: 7 }, como_quien_recibe: { recibiste: 2 } });
  });

  it.each([
    [{ oferta: 4, minimo_aceptable: 3 }, { oferta: 5, minimo_aceptable: 4 }, 6 + 5],
    [{ oferta: 2, minimo_aceptable: 6 }, { oferta: 5, minimo_aceptable: 4 }, 0 + 0],
    [{ oferta: 10, minimo_aceptable: 0 }, { oferta: 0, minimo_aceptable: 10 }, 0 + 0],
  ])("ultimátum %o contra %o paga %i", (propia, otra, esperado) => {
    expect(pagoUltimatum(propia, otra)[0]).toBe(esperado);
  });

  it("confianza: lo enviado llega triplicado y cada quien devuelve según su tabla", () => {
    const tercio = tablaProporcional(1 / 3);
    const [ganadas, detalle] = pagoConfianza({ envia: 4, devuelve: tercio }, { envia: 5, devuelve: tercio });
    expect(detalle.como_quien_envia).toEqual({ enviaste: 4, llego_triplicado: 12, te_devolvieron: 4, ganaste: 10 });
    expect(detalle.como_quien_recibe).toEqual({ te_enviaron: 5, recibiste_triplicado: 15, devolviste: 5, ganaste: 10 });
    expect(ganadas).toBe(20);
  });

  it.each([
    [5, [6, 5, 5], true, 11, 16],
    [4, [5, 4, 4], false, 0, 6],
    [0, [10, 10, 5], true, 13, 23],
  ])("bienes públicos: aporta %i con %o", (aporta, otros, seLogro, aCadaUno, ganaste) => {
    const [ganadas, detalle] = pagoBienes({ aporta }, otros.map((a) => ({ aporta: a })));
    expect(detalle.se_logro).toBe(seLogro);
    expect(detalle.a_cada_uno).toBe(aCadaUno);
    expect(ganadas).toBe(ganaste);
    expect(detalle.aportes_otros).toEqual([...otros].sort((a, b) => b - a));
  });

  it("la tabla de devolución necesita los 10 montos y ninguno pasa de lo que llega", () => {
    expect(RECIBIDOS).toEqual([3, 6, 9, 12, 15, 18, 21, 24, 27, 30]);
    expect(tablaCompleta(tablaProporcional(0.5))).toBe(true);
    expect(tablaCompleta({ ...tablaProporcional(0.5), "9": null })).toBe(false);
    expect(tablaCompleta({ ...tablaProporcional(0.5), "9": 10 })).toBe(false);
  });

  it("explica igual que la API (los ejemplos de contratos)", () => {
    for (const r of resultados.resultados) {
      expect(explicar(r.juego as JuegoConfianza, r.detalle as DetallePorJuego[JuegoConfianza])).toBe(r.explicacion);
    }
  });

  it("fichas y fechas en español", () => {
    expect(fichas(1)).toBe("1 ficha");
    expect(fichas(0)).toBe("0 fichas");
    expect(fechaLarga("2026-12-13")).toBe("domingo 13 de diciembre");
  });
});

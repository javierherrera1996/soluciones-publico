// Los juegos falsos califican igual que api/app/juegos/calificar.py: con las respuestas de ejemplo dan los
// resultados de ejemplo de contratos/ejemplos/ (salvo p_dominio, que sale del BKT de la API).
import { setupServer } from "msw/node";
import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";
import filaRespuesta from "../../contratos/ejemplos/juego_la_fila_respuesta.json";
import filaResultado from "../../contratos/ejemplos/juego_la_fila_resultado.json";
import qlfRespuesta from "../../contratos/ejemplos/juego_que_le_falto_respuesta.json";
import qlfResultado from "../../contratos/ejemplos/juego_que_le_falto_resultado.json";
import termRespuesta from "../../contratos/ejemplos/juego_termometro_respuesta.json";
import termResultado from "../../contratos/ejemplos/juego_termometro_resultado.json";
import { crearClienteApi } from "../src/lib/api";
import { TOKEN_SIMULADO } from "../src/sesion/fuentes";
import { PREGUNTAS_FALSAS, reiniciarJuegosFalsos } from "./juegos";
import { manejadores } from "./manejadores";

const servidor = setupServer(...manejadores);
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
beforeEach(() => reiniciarJuegosFalsos());
afterAll(() => servidor.close());

const usuario = crearClienteApi({ baseUrl: "https://api.ejemplo.test", obtenerToken: async () => TOKEN_SIMULADO.usuario });
const admin = crearClienteApi({ baseUrl: "https://api.ejemplo.test", obtenerToken: async () => TOKEN_SIMULADO.admin });

/** El resultado sin p_dominio_antes ni p_dominio_despues. */
function sinDominio<T extends { habilidades: Array<Record<string, unknown>> }>(r: T): T {
  return { ...r, habilidades: r.habilidades.map(({ id, aciertos, total }) => ({ id, aciertos, total })) };
}

describe("juegos falsos", () => {
  it("¿Qué le faltó? califica como la API", async () => {
    const r = await usuario.post<typeof qlfResultado>("/v1/juegos/que_le_falto/qlf-004/respuesta", qlfRespuesta);
    expect(r).toEqual({ ...sinDominio(qlfResultado), repetido: false });
  });

  it("Termómetro califica como la API", async () => {
    const r = await usuario.post<typeof termResultado>("/v1/juegos/termometro/term-001/respuesta", termRespuesta);
    expect(r).toEqual(sinDominio(termResultado));
  });

  it("La fila califica como la API", async () => {
    const r = await usuario.post<typeof filaResultado>("/v1/juegos/la_fila/fila-001/respuesta", filaRespuesta);
    expect(r).toEqual({ ...sinDominio(filaResultado), repetido: false });
  });

  it("la segunda vez el resultado dice repetido", async () => {
    await usuario.post("/v1/juegos/la_fila/fila-001/respuesta", filaRespuesta);
    const r = await usuario.post<{ repetido: boolean }>("/v1/juegos/la_fila/fila-001/respuesta", filaRespuesta);
    expect(r.repetido).toBe(true);
  });

  it("responde VALIDACION si la respuesta no encaja", async () => {
    await expect(
      usuario.post("/v1/juegos/la_fila/fila-001/respuesta", { orden: ["gestante", "senora"] }),
    ).rejects.toMatchObject({ codigo: "VALIDACION", estado: 422 });
    await expect(
      usuario.post("/v1/juegos/termometro/term-001/respuesta", { elegidas: ["a"] }),
    ).rejects.toMatchObject({ codigo: "VALIDACION" });
    await expect(
      usuario.post("/v1/juegos/que_le_falto/qlf-004/respuesta", { marcadas: ["nada"] }),
    ).rejects.toMatchObject({ codigo: "VALIDACION" });
  });

  it("solo el usuario juega", async () => {
    await expect(admin.get("/v1/juegos/la_fila/siguiente")).rejects.toMatchObject({ codigo: "SIN_PERMISO" });
    await expect(admin.get("/v1/preguntas/siguiente")).rejects.toMatchObject({ codigo: "SIN_PERMISO" });
  });

  it("un juego que no existe responde NO_ENCONTRADO", async () => {
    await expect(usuario.get("/v1/juegos/otro/siguiente")).rejects.toMatchObject({ codigo: "NO_ENCONTRADO" });
  });

  it("las preguntas rotan y se califican con su correcta", async () => {
    const ids: string[] = [];
    for (let i = 0; i < PREGUNTAS_FALSAS.length; i++) ids.push((await usuario.get<{ id: string }>("/v1/preguntas/siguiente")).id);
    expect(new Set(ids).size).toBe(PREGUNTAS_FALSAS.length);
    const r = await usuario.post<{ correcta: boolean; indice_correcto: number; fuentes: unknown[] }>(
      "/v1/preguntas/m-derechos-01/respuesta",
      { elegida: 1 },
    );
    expect(r).toMatchObject({ correcta: true, indice_correcto: 1 });
    expect(r.fuentes.length).toBeGreaterThan(0);
    await expect(usuario.post("/v1/preguntas/m-derechos-01/respuesta", { elegida: 9 })).rejects.toMatchObject({
      codigo: "VALIDACION",
    });
  });

  it("cierra la lección con el momento que llega", async () => {
    const r = await usuario.post<{ momento: string; juego: string }>("/v1/juegos/pregunta_manual/leccion", {
      preguntas: ["m-derechos-01"],
      momento: "reto",
    });
    expect(r).toMatchObject({ juego: "pregunta_manual", momento: "reto" });
  });
});

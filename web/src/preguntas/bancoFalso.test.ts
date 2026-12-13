// El banco falso de web/mocks/preguntas.ts, con el cliente real: el modo mocks responde como la API.
import { setupServer } from "msw/node";
import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";
import nuevaEjemplo from "../../../contratos/ejemplos/nueva_pregunta.json";
import { bancoFalso, manejadoresPreguntas, SIN_CITA } from "../../mocks/preguntas";
import { crearClienteApi } from "../lib/api";
import type { Rol } from "../lib/tipos";
import { TOKEN_SIMULADO } from "../sesion/fuentes";
import type { ListaPreguntasAdmin, PreguntaAdmin } from "./tipos";

const servidor = setupServer(...manejadoresPreguntas);
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
beforeEach(() => bancoFalso.reiniciar());
afterAll(() => servidor.close());

const cliente = (rol: Rol | null) =>
  crearClienteApi({ baseUrl: "https://api.ejemplo.test", obtenerToken: async () => (rol ? TOKEN_SIMULADO[rol] : null) });
const admin = cliente("admin");
const ids = (lista: ListaPreguntasAdmin) => lista.preguntas.map((p) => p.id);
const DOC = "4d5e6f70-8192-4a3b-9c4d-5e6f7a8b9c0d";

describe("banco falso de preguntas", () => {
  it("pide sesión de admin", async () => {
    await expect(cliente(null).get("/v1/admin/preguntas")).rejects.toMatchObject({ codigo: "NO_AUTENTICADO" });
    await expect(cliente("usuario").get("/v1/admin/preguntas")).rejects.toMatchObject({ codigo: "SIN_PERMISO" });
  });

  it("lista borradores primero, filtra y cuenta todas", async () => {
    const todas = await admin.get<ListaPreguntasAdmin>("/v1/admin/preguntas");
    expect(ids(todas)).toEqual(["ia-7c1e9a2b", "ia-ejemplo-sin-cita", "alterado-p1", "manual-ejemplo-1", "manual-ejemplo-2"]);
    expect(todas.conteo).toEqual({ todas: 5, borrador: 2, aprobada: 2, descartada: 1 });
    const ia = await admin.get<ListaPreguntasAdmin>("/v1/admin/preguntas?origen=ia&q=ESPERA");
    expect(ids(ia)).toEqual(["ia-ejemplo-sin-cita"]);
    expect(ia.conteo.todas).toBe(5);
    await expect(admin.get("/v1/admin/preguntas?estado=publicada")).rejects.toMatchObject({ codigo: "VALIDACION" });
  });

  it("aprueba solo con la cita verificada y la recalcula al editar", async () => {
    await expect(admin.patch("/v1/admin/preguntas/ia-ejemplo-sin-cita", { estado: "aprobada" })).rejects.toMatchObject({
      codigo: "VALIDACION",
      message: SIN_CITA,
    });
    const fuente = { tipo: "documento", referencia: "Circular", texto: "«Quien tome turno antes de la hora de cierre»", documento_id: DOC };
    const corregida = await admin.patch<PreguntaAdmin>("/v1/admin/preguntas/ia-ejemplo-sin-cita", { fuentes: [fuente], estado: "aprobada" });
    expect([corregida.estado, corregida.cita_verificada]).toEqual(["aprobada", true]);
    await expect(admin.patch("/v1/admin/preguntas/no-existe", { estado: "aprobada" })).rejects.toMatchObject({ codigo: "NO_ENCONTRADO" });
    await expect(admin.patch("/v1/admin/preguntas/alterado-p1", { tipo: "verdadero_falso" })).rejects.toMatchObject({ codigo: "VALIDACION" });
  });

  it("crea preguntas manuales, aprobadas si no dicen otra cosa", async () => {
    const creada = await admin.post<PreguntaAdmin>("/v1/admin/preguntas", nuevaEjemplo);
    expect(creada).toMatchObject({ origen: "manual", estado: "aprobada", cita_verificada: true, imagen: null });
    expect(creada.id).toMatch(/^manual-[0-9a-f]{12}$/);
    const sinCita = { ...nuevaEjemplo, fuentes: [{ tipo: "documento", referencia: "Circular", texto: "Esto no está en la circular.", documento_id: DOC }] };
    await expect(admin.post("/v1/admin/preguntas", sinCita)).rejects.toMatchObject({ message: SIN_CITA });
    const borrador = await admin.post<PreguntaAdmin>("/v1/admin/preguntas", { ...sinCita, estado: "borrador" });
    expect([borrador.estado, borrador.cita_verificada]).toEqual(["borrador", false]);
    expect((await admin.get<ListaPreguntasAdmin>("/v1/admin/preguntas")).conteo.todas).toBe(7);
  });
});

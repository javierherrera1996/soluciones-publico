// El medidor de uso en modo mocks: el admin lo ve con el ejemplo del contrato; el usuario recibe SIN_PERMISO.
import { setupServer } from "msw/node";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import ejemplo from "../../contratos/ejemplos/uso_ia_hoy.json";
import { comprobarUsoIa, RUTA_USO_IA_HOY, type UsoIaHoy } from "../src/componentes/uso-ia/consultas";
import { crearClienteApi } from "../src/lib/api";
import type { Rol } from "../src/lib/tipos";
import { TOKEN_SIMULADO } from "../src/sesion/fuentes";
import { manejadores } from "./manejadores";

const servidor = setupServer(...manejadores);
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
afterAll(() => servidor.close());

const cliente = (rol: Rol | null) =>
  crearClienteApi({ baseUrl: "https://api.ejemplo.test", obtenerToken: async () => (rol ? TOKEN_SIMULADO[rol] : null) });

describe("GET /v1/admin/uso-ia/hoy (mock)", () => {
  it("el admin recibe el ejemplo del contrato con la fecha de hoy", async () => {
    const uso = comprobarUsoIa(await cliente("admin").get<UsoIaHoy>(RUTA_USO_IA_HOY));
    expect(uso.gasto_usd).toBe(ejemplo.gasto_usd);
    expect(uso.tope_usd).toBe(ejemplo.tope_usd);
    expect(uso.por_tarea.map((t) => t.tarea)).toEqual(ejemplo.por_tarea.map((t) => t.tarea));
    expect(uso.fecha).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });

  it("un usuario recibe SIN_PERMISO y sin sesión NO_AUTENTICADO", async () => {
    await expect(cliente("usuario").get(RUTA_USO_IA_HOY)).rejects.toMatchObject({ codigo: "SIN_PERMISO", estado: 403 });
    await expect(cliente(null).get(RUTA_USO_IA_HOY)).rejects.toMatchObject({ codigo: "NO_AUTENTICADO", estado: 401 });
  });

  it("rechaza una respuesta sin la forma del contrato", () => {
    expect(() => comprobarUsoIa({ gasto_usd: 1 })).toThrow();
  });
});

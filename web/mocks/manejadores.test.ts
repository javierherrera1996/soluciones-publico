// Prueba los manejadores de MSW con el cliente real de la API, para que el modo mocks responda como la API.
import { setupServer } from "msw/node";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import listaUsuarios from "../../contratos/ejemplos/lista_usuarios.json";
import yoAdmin from "../../contratos/ejemplos/yo.admin.json";
import yoUsuario from "../../contratos/ejemplos/yo.json";
import { crearClienteApi, ErrorApi } from "../src/lib/api";
import type { Rol } from "../src/lib/tipos";
import { TOKEN_SIMULADO } from "../src/sesion/fuentes";
import { manejadores } from "./manejadores";

const servidor = setupServer(...manejadores);
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
afterAll(() => servidor.close());

const cliente = (rol: Rol | null) =>
  crearClienteApi({ baseUrl: "https://api.ejemplo.test", obtenerToken: async () => (rol ? TOKEN_SIMULADO[rol] : null) });

describe("servidor falso", () => {
  it("GET /v1/yo devuelve yo.json o yo.admin.json según el rol", async () => {
    await expect(cliente("usuario").get("/v1/yo")).resolves.toEqual(yoUsuario);
    await expect(cliente("admin").get("/v1/yo")).resolves.toEqual(yoAdmin);
  });

  it("sin sesión responde NO_AUTENTICADO", async () => {
    await expect(cliente(null).get("/v1/yo")).rejects.toMatchObject({ codigo: "NO_AUTENTICADO", estado: 401 });
  });

  it("aplica los permisos por rol", async () => {
    const e = await cliente("usuario").get("/v1/admin/usuarios").catch((x: unknown) => x);
    expect(e).toBeInstanceOf(ErrorApi);
    expect(e).toMatchObject({ codigo: "SIN_PERMISO", estado: 403 });
    await expect(cliente("admin").get("/v1/casos/siguiente")).rejects.toMatchObject({ codigo: "SIN_PERMISO" });
  });

  it("filtra la lista de usuarios por rol y búsqueda", async () => {
    type Lista = typeof listaUsuarios;
    const admins = await cliente("admin").get<Lista>("/v1/admin/usuarios?rol=admin");
    expect(admins.usuarios.map((u) => u.perfil.rol)).toEqual(["admin"]);
    const laura = await cliente("admin").get<Lista>("/v1/admin/usuarios?q=laura");
    expect(laura.usuarios.map((u) => u.perfil.nombre)).toEqual(["Laura Gómez"]);
  });

  it("un admin no cambia su propio rol", async () => {
    await expect(
      cliente("admin").patch(`/v1/admin/usuarios/${yoAdmin.perfil.id}`, { rol: "usuario" }),
    ).rejects.toMatchObject({ codigo: "SIN_PERMISO" });
    const cambiado = await cliente("admin").patch<{ rol: Rol }>(`/v1/admin/usuarios/${yoUsuario.perfil.id}`, { rol: "admin" });
    expect(cambiado.rol).toBe("admin");
  });
});

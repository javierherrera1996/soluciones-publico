// mocks/notificaciones.ts con el cliente real de la API, para que el modo mocks responda como la API (SPEC §5.1).
import { setupServer } from "msw/node";
import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";
import clavePush from "../../../contratos/ejemplos/clave_push.json";
import listaEjemplo from "../../../contratos/ejemplos/lista_notificaciones.json";
import preferenciasEjemplo from "../../../contratos/ejemplos/preferencias_notificacion.json";
import suscripcion from "../../../contratos/ejemplos/suscripcion_push.json";
import { manejadoresNotificaciones, reiniciarNotificaciones } from "../../mocks/notificaciones";
import { crearClienteApi } from "../lib/api";
import type { Rol } from "../lib/tipos";
import { TOKEN_SIMULADO } from "../sesion/fuentes";
import { crearClienteAvisos } from "./cliente";
import type { ListaNotificaciones } from "./tipos";

const servidor = setupServer(...manejadoresNotificaciones);
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
beforeEach(() => reiniciarNotificaciones());
afterAll(() => servidor.close());

const opciones = (rol: Rol | null) => ({
  baseUrl: "https://api.ejemplo.test",
  obtenerToken: async () => (rol ? TOKEN_SIMULADO[rol] : null),
});
const api = (rol: Rol | null) => crearClienteApi(opciones(rol));
const avisos = (rol: Rol | null) => crearClienteAvisos(opciones(rol));
const [RACHA] = listaEjemplo.notificaciones;

describe("servidor falso de avisos", () => {
  it("sin sesión responde NO_AUTENTICADO en todas las rutas", async () => {
    const pedidos = [
      api(null).get("/v1/notificaciones"),
      api(null).post(`/v1/notificaciones/${RACHA!.id}/leida`),
      api(null).get("/v1/notificaciones/preferencias"),
      avisos(null).put("/v1/notificaciones/preferencias", preferenciasEjemplo),
      api(null).get("/v1/notificaciones/clave"),
      api(null).post("/v1/notificaciones/suscripcion", suscripcion),
      avisos(null).delete("/v1/notificaciones/suscripcion", suscripcion),
    ];
    for (const pedido of pedidos) await expect(pedido).rejects.toMatchObject({ codigo: "NO_AUTENTICADO", estado: 401 });
  });

  it("la campana del usuario trae el ejemplo del contrato; la del admin, solo la bienvenida", async () => {
    await expect(api("usuario").get("/v1/notificaciones")).resolves.toEqual(listaEjemplo);
    const admin = await api("admin").get<ListaNotificaciones>("/v1/notificaciones");
    expect(admin.notificaciones.map((n) => n.tipo)).toEqual(["sistema"]);
    expect(admin.sin_leer).toBe(0);
  });

  it("marca como leído y baja el conteo; un aviso que no existe es NO_ENCONTRADO", async () => {
    const leido = await api("usuario").post(`/v1/notificaciones/${RACHA!.id}/leida`);
    expect(leido).toEqual({ ...RACHA, leida: true });
    expect((await api("usuario").get<ListaNotificaciones>("/v1/notificaciones")).sin_leer).toBe(0);
    await expect(api("usuario").post("/v1/notificaciones/00000000-0000-4000-8000-000000000000/leida")).rejects.toMatchObject({
      codigo: "NO_ENCONTRADO",
      estado: 404,
    });
  });

  it("guarda las preferencias completas y rechaza las que no siguen el contrato", async () => {
    await expect(api("usuario").get("/v1/notificaciones/preferencias")).resolves.toEqual(preferenciasEjemplo);
    const nuevas = { recordatorio_activo: false, hora_recordatorio: null, push_activo: true };
    await expect(avisos("usuario").put("/v1/notificaciones/preferencias", nuevas)).resolves.toEqual(nuevas);
    await expect(api("usuario").get("/v1/notificaciones/preferencias")).resolves.toEqual(nuevas);
    for (const malo of [
      { ...nuevas, hora_recordatorio: 24 },
      { ...nuevas, hora_recordatorio: 7.5 },
      { recordatorio_activo: true, push_activo: false },
      { ...nuevas, extra: 1 },
      { ...nuevas, push_activo: "sí" },
    ]) {
      await expect(avisos("usuario").put("/v1/notificaciones/preferencias", malo)).rejects.toMatchObject({ codigo: "VALIDACION" });
    }
  });

  it("entrega la llave pública y acepta o borra la suscripción con 204", async () => {
    await expect(api("admin").get("/v1/notificaciones/clave")).resolves.toEqual(clavePush);
    await expect(api("usuario").post("/v1/notificaciones/suscripcion", suscripcion)).resolves.toBeNull();
    await expect(avisos("usuario").delete("/v1/notificaciones/suscripcion", suscripcion)).resolves.toBeNull();
    await expect(
      api("usuario").post("/v1/notificaciones/suscripcion", { ...suscripcion, endpoint: "http://inseguro.ejemplo.test" }),
    ).rejects.toMatchObject({ codigo: "VALIDACION" });
  });
});

import { setupServer } from "msw/node";
import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";
import listaDocumentos from "../../../contratos/ejemplos/lista_documentos.json";
import { manejadores } from "../../mocks/manejadores";
import { PREGUNTAS_POR_LLAMADA, reiniciarDocumentos } from "../../mocks/documentos";
import { crearClienteApi, ErrorApi, MENSAJE_INESPERADO } from "../lib/api";
import type { Rol } from "../lib/tipos";
import { TOKEN_SIMULADO } from "../sesion/fuentes";
import {
  leerArchivo,
  MAX_TEXTO,
  MENSAJE_DEMO,
  MENSAJE_IA_NO_DISPONIBLE,
  mensajeErrorDocumentos,
  tituloDeArchivo,
} from "./consultas";
import type { Documento, ListaDocumentos } from "./tipos";

describe("leer un archivo", () => {
  it("lee .txt y .md, sin BOM y con saltos de línea \\n", async () => {
    const md = new File(["﻿Línea uno\r\nLínea dos"], "Circular-Horarios.MD");
    await expect(leerArchivo(md)).resolves.toEqual({ titulo: "Circular Horarios", texto: "Línea uno\nLínea dos" });
    const txt = new File(["Texto de ejemplo."], "manual_atencion.txt");
    await expect(leerArchivo(txt)).resolves.toEqual({ titulo: "manual atencion", texto: "Texto de ejemplo." });
  });

  it("rechaza lo que no es texto, lo vacío y lo muy largo", async () => {
    await expect(leerArchivo(new File(["x"], "manual.docx"))).rejects.toThrow(/Solo se pueden leer archivos .txt o .md/);
    await expect(leerArchivo(new File([" \n "], "vacio.txt"))).rejects.toThrow("El archivo está vacío.");
    await expect(leerArchivo(new File(["a".repeat(MAX_TEXTO + 1)], "largo.txt"))).rejects.toThrow(/muy largo/);
  });

  it("el título sugerido cabe en 200 caracteres", () => {
    expect(tituloDeArchivo(`${"a".repeat(300)}.txt`)).toHaveLength(200);
    expect(tituloDeArchivo("sin-extension")).toBe("sin extension");
  });
});

describe("mensajes de error", () => {
  it("NO_DISPONIBLE: la IA no está disponible", () => {
    const e = new ErrorApi("NO_DISPONIBLE", "El servicio no está disponible en este momento.", true, 503);
    expect(mensajeErrorDocumentos(e, false)).toBe(MENSAJE_IA_NO_DISPONIBLE);
  });

  it("la cuenta demo recibe su propio mensaje; los demás, el de la API", () => {
    const sinPermiso = new ErrorApi("SIN_PERMISO", "Tu rol no permite hacer esto.", false, 403);
    expect(mensajeErrorDocumentos(sinPermiso, true)).toBe(MENSAJE_DEMO);
    expect(mensajeErrorDocumentos(sinPermiso, false)).toBe("Tu rol no permite hacer esto.");
    const validacion = new ErrorApi("VALIDACION", "Parece que el texto trae un correo.", false, 422);
    expect(mensajeErrorDocumentos(validacion, false)).toBe("Parece que el texto trae un correo.");
    expect(mensajeErrorDocumentos(new Error("x"), false)).toBe(MENSAJE_INESPERADO);
  });
});

describe("servidor falso de documentos", () => {
  const servidor = setupServer(...manejadores);
  beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
  beforeEach(() => reiniciarDocumentos());
  afterAll(() => servidor.close());

  const cliente = (rol: Rol | null) =>
    crearClienteApi({ baseUrl: "https://api.ejemplo.test", obtenerToken: async () => (rol ? TOKEN_SIMULADO[rol] : null) });

  it("responde la lista del contrato solo a un admin", async () => {
    await expect(cliente("admin").get("/v1/admin/documentos")).resolves.toEqual(listaDocumentos);
    await expect(cliente("usuario").get("/v1/admin/documentos")).rejects.toMatchObject({ codigo: "SIN_PERMISO" });
    await expect(cliente(null).get("/v1/admin/documentos")).rejects.toMatchObject({ codigo: "NO_AUTENTICADO" });
  });

  it("guarda lo que se sube y rechaza datos personales", async () => {
    const nuevo = await cliente("admin").post<Documento>("/v1/admin/documentos", { titulo: " Nuevo ", texto: "Texto." });
    expect(nuevo).toMatchObject({ titulo: "Nuevo", estado: "listo", preguntas_generadas: 0, error: null });
    const lista = await cliente("admin").get<ListaDocumentos>("/v1/admin/documentos");
    expect(lista.documentos[0].id).toBe(nuevo.id);

    for (const texto of ["Llame al 310 555 0101.", "Con cédula 52.123.456.", "Escriba a ana.diaz@ejemplo.test."]) {
      await expect(cliente("admin").post("/v1/admin/documentos", { titulo: "Caso", texto })).rejects.toMatchObject({
        codigo: "VALIDACION",
        estado: 422,
      });
    }
    await expect(cliente("admin").post("/v1/admin/documentos", { titulo: "", texto: "x" })).rejects.toMatchObject({
      codigo: "VALIDACION",
    });
  });

  it("generar suma preguntas y deja el documento listo; 404 si no existe", async () => {
    const [conError] = listaDocumentos.documentos;
    const generado = await cliente("admin").post<Documento>(`/v1/admin/documentos/${conError.id}/generar`);
    expect(generado).toMatchObject({ estado: "listo", error: null, preguntas_generadas: PREGUNTAS_POR_LLAMADA });
    await expect(
      cliente("admin").post("/v1/admin/documentos/9d9d9d9d-0000-4000-8000-000000000000/generar"),
    ).rejects.toMatchObject({ codigo: "NO_ENCONTRADO" });
    await expect(cliente("usuario").post(`/v1/admin/documentos/${conError.id}/generar`)).rejects.toMatchObject({
      codigo: "SIN_PERMISO",
    });
  });
});

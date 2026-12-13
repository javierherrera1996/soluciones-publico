// Tipos escritos a mano, iguales a contratos/schemas/. Si un schema cambia, cambia aquí en el mismo PR.

/** procesando: la IA está escribiendo. listo: se puede generar (de nuevo). error: la última vez falló. */
export type EstadoDocumento = "procesando" | "listo" | "error";

/** documento.schema.json: un documento sin su texto. */
export type Documento = {
  id: string;
  titulo: string;
  estado: EstadoDocumento;
  creado: string;
  preguntas_generadas: number;
  error: string | null;
};

/** lista_documentos.schema.json: GET /v1/admin/documentos, el más reciente primero. */
export type ListaDocumentos = { documentos: Documento[] };

/** nuevo_documento.schema.json: POST /v1/admin/documentos. */
export type NuevoDocumento = { titulo: string; texto: string };

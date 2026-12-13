import type { CodigoError, CuerpoError } from "./tipos";

export type { CodigoError, CuerpoError, EstadoJuego, Liga, Perfil, ProveedorIngreso, Rol, Yo } from "./tipos";

/** Códigos que solo existen en el front: la API no respondió o respondió algo fuera del contrato. */
export type CodigoErrorFront = CodigoError | "SIN_CONEXION" | "INESPERADO";

/** Error de la API ya convertido. Igual a `ErrorApi` de api/app/errores.py, más `estado` (HTTP; 0 sin conexión). */
export class ErrorApi extends Error {
  override readonly name = "ErrorApi";

  constructor(
    readonly codigo: CodigoErrorFront,
    mensaje: string,
    readonly reintentable: boolean,
    readonly estado: number,
  ) {
    super(mensaje);
  }
}

// Mismos textos que api/app/errores.py, para cuando la respuesta no trae el cuerpo del contrato.
const PREDETERMINADOS: Record<CodigoError, { estado: number; mensaje: string; reintentable: boolean }> = {
  NO_AUTENTICADO: { estado: 401, mensaje: "Tu sesión no es válida o venció. Vuelve a entrar.", reintentable: false },
  SIN_PERMISO: { estado: 403, mensaje: "Tu rol no permite hacer esto.", reintentable: false },
  NO_ENCONTRADO: { estado: 404, mensaje: "No encontramos lo que buscas.", reintentable: false },
  VALIDACION: { estado: 422, mensaje: "Revisa los datos enviados.", reintentable: false },
  SESION_CERRADA: { estado: 409, mensaje: "Esta conversación ya terminó.", reintentable: false },
  LIMITE: { estado: 429, mensaje: "Vas muy rápido. Espera un momento e intenta de nuevo.", reintentable: true },
  LLM_NO_DISPONIBLE: { estado: 503, mensaje: "El ciudadano no respondió a tiempo. Intenta de nuevo.", reintentable: true },
  SALIDA_INVALIDA: { estado: 502, mensaje: "No pudimos calificar esta respuesta. Intenta de nuevo.", reintentable: true },
  // Un servicio del que depende la ruta no está configurado o no responde (p. ej. la IA sin ANTHROPIC_API_KEY).
  NO_DISPONIBLE: {
    estado: 503,
    mensaje: "El servicio no está disponible en este momento. Intenta en un momento.",
    reintentable: true,
  },
};

const CODIGOS = Object.keys(PREDETERMINADOS) as CodigoError[];

// Estados HTTP que significan lo mismo aunque el cuerpo no siga el contrato (p. ej. un 404 de FastAPI o de Vercel).
const CODIGO_POR_ESTADO: Partial<Record<number, CodigoError>> = {
  401: "NO_AUTENTICADO",
  403: "SIN_PERMISO",
  404: "NO_ENCONTRADO",
  409: "SESION_CERRADA",
  422: "VALIDACION",
  429: "LIMITE",
};

export const MENSAJE_SIN_CONEXION = "No pudimos conectarnos. Revisa tu internet e intenta de nuevo.";
export const MENSAJE_INESPERADO = "Algo salió mal de nuestro lado. Intenta de nuevo en un momento.";

/** true si `cuerpo` es `{"error": {"codigo", "mensaje", "reintentable"}}` con un código del contrato. */
export function esCuerpoError(cuerpo: unknown): cuerpo is CuerpoError {
  if (typeof cuerpo !== "object" || cuerpo === null || !("error" in cuerpo)) return false;
  const e = (cuerpo as { error: unknown }).error;
  if (typeof e !== "object" || e === null) return false;
  const { codigo, mensaje, reintentable } = e as Record<string, unknown>;
  return (
    typeof codigo === "string" &&
    CODIGOS.includes(codigo as CodigoError) &&
    typeof mensaje === "string" &&
    mensaje.length > 0 &&
    typeof reintentable === "boolean"
  );
}

/** Convierte una respuesta fallida (estado HTTP y cuerpo ya leído) en un ErrorApi. */
export function convertirError(estado: number, cuerpo: unknown): ErrorApi {
  if (esCuerpoError(cuerpo)) {
    const { codigo, mensaje, reintentable } = cuerpo.error;
    return new ErrorApi(codigo, mensaje, reintentable, estado);
  }
  const codigo = CODIGO_POR_ESTADO[estado];
  if (codigo) {
    const { mensaje, reintentable } = PREDETERMINADOS[codigo];
    return new ErrorApi(codigo, mensaje, reintentable, estado);
  }
  return new ErrorApi("INESPERADO", MENSAJE_INESPERADO, estado >= 500, estado);
}

export type OpcionesCliente = {
  /** URL base de la API, p. ej. https://cuidadores-api.vercel.app. Vacía = mismo origen. */
  baseUrl: string;
  /** Token de acceso de la sesión vigente, o null si nadie ha entrado. */
  obtenerToken: () => Promise<string | null>;
  /** Para pruebas. Por defecto, el fetch global. */
  fetch?: typeof fetch;
};

export type ClienteApi = {
  get<T>(ruta: string): Promise<T>;
  post<T>(ruta: string, cuerpo?: unknown): Promise<T>;
  patch<T>(ruta: string, cuerpo?: unknown): Promise<T>;
  put<T>(ruta: string, cuerpo?: unknown): Promise<T>;
};

/** Cliente de la API: agrega `Authorization: Bearer <token>` y lanza ErrorApi si algo falla. */
export function crearClienteApi({ baseUrl, obtenerToken, fetch: hacerFetch }: OpcionesCliente): ClienteApi {
  const base = baseUrl.replace(/\/+$/, "");
  const pedirRed = hacerFetch ?? ((entrada: RequestInfo | URL, init?: RequestInit) => fetch(entrada, init));

  async function pedir<T>(metodo: string, ruta: string, cuerpo?: unknown): Promise<T> {
    const token = await obtenerToken();
    const cabeceras: Record<string, string> = { Accept: "application/json" };
    if (token) cabeceras.Authorization = `Bearer ${token}`;
    if (cuerpo !== undefined) cabeceras["Content-Type"] = "application/json";

    let respuesta: Response;
    try {
      respuesta = await pedirRed(`${base}${ruta}`, {
        method: metodo,
        headers: cabeceras,
        body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
      });
    } catch {
      throw new ErrorApi("SIN_CONEXION", MENSAJE_SIN_CONEXION, true, 0);
    }

    const texto = await respuesta.text();
    let datos: unknown = null;
    if (texto) {
      try {
        datos = JSON.parse(texto);
      } catch {
        datos = texto;
      }
    }
    if (!respuesta.ok) throw convertirError(respuesta.status, datos);
    return datos as T;
  }

  return {
    get: (ruta) => pedir("GET", ruta),
    post: (ruta, cuerpo) => pedir("POST", ruta, cuerpo),
    patch: (ruta, cuerpo) => pedir("PATCH", ruta, cuerpo),
    put: (ruta, cuerpo) => pedir("PUT", ruta, cuerpo),
  };
}

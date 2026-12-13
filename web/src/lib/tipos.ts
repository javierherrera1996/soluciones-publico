// Tipos escritos a mano, iguales a contratos/schemas/. Si un schema cambia, cambia aquí en el mismo PR.

export type Rol = "usuario" | "admin";

/** Proveedor con el que entró la persona (perfil.schema.json). */
export type ProveedorIngreso = "google" | "azure" | "email" | null;

/** perfil.schema.json */
export type Perfil = {
  id: string;
  correo: string;
  nombre: string | null;
  rol: Rol;
  proveedor: ProveedorIngreso;
  es_demo: boolean;
  entidad: string | null;
};

export type Liga = "bronce" | "plata" | "oro" | "diamante";

/** estado_juego.schema.json */
export type EstadoJuego = {
  racha: number;
  xp_total: number;
  xp_semana: number;
  meta_diaria: number;
  xp_hoy: number;
  liga: Liga;
};

/** yo.schema.json: GET /v1/yo. `juego` es null para un admin. */
export type Yo = {
  perfil: Perfil;
  juego: EstadoJuego | null;
};

/** error.schema.json (SPEC §5.2) */
export type CodigoError =
  | "NO_AUTENTICADO"
  | "SIN_PERMISO"
  | "NO_ENCONTRADO"
  | "VALIDACION"
  | "SESION_CERRADA"
  | "LIMITE"
  | "LLM_NO_DISPONIBLE"
  | "SALIDA_INVALIDA"
  | "NO_DISPONIBLE";

export type CuerpoError = {
  error: { codigo: CodigoError; mensaje: string; reintentable: boolean };
};

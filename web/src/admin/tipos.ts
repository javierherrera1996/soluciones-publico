// Tipos escritos a mano, iguales a contratos/schemas/. Si un schema cambia, cambia aquí en el mismo PR.
import type { Perfil, Rol } from "../lib/tipos";

/** usuario_admin.schema.json: una persona en la lista del admin. */
export type UsuarioAdmin = {
  perfil: Perfil;
  /** null para un admin (no practica). */
  racha: number | null;
  /** Fecha "AAAA-MM-DD" o null si nunca ha practicado. */
  ultima_practica: string | null;
  /** 0015: completó «Tu registro» con la autorización de datos. Opcional en el contrato. */
  registro_completo?: boolean;
};

/** Cuántas personas hay por rol. La API cuenta a todos, sin aplicar los filtros. */
export type ConteoRoles = { todos: number; admin: number; usuario: number };

/** lista_usuarios.schema.json: GET /v1/admin/usuarios?rol=&q= */
export type ListaUsuarios = { usuarios: UsuarioAdmin[]; conteo: ConteoRoles };

/** cambio_rol.schema.json: PATCH /v1/admin/usuarios/{id} */
export type CambioRol = { rol: Rol };

/** Filtros de la lista: rol null = todos; q es el texto del buscador. */
export type FiltroUsuarios = { rol: Rol | null; q: string };

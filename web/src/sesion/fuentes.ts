import type { Session, SupabaseClient } from "@supabase/supabase-js";
import { entrarDemo, type OpcionesDemo } from "../lib/demo";
import {
  AVISO_ENLACE_VENCIDO,
  AVISO_REGRESO_FALLIDO,
  enlaceDeCorreo,
  crearCuentaConCorreo,
  entrarConCorreo,
  quitarParametrosDeRegreso,
} from "../lib/supabase";
import type { Rol } from "../lib/tipos";

/** Lo mínimo que el front necesita de una sesión: quién es (para la caché) y su token (para la API). */
export type Sesion = { usuarioId: string; token: string };

/** De dónde sale la sesión: Supabase en la app real, localStorage en modo mocks. */
export interface FuenteSesion {
  leer(): Promise<Sesion | null>;
  /** Avisa cada vez que alguien entra, sale o se renueva el token. Devuelve cómo dejar de escuchar. */
  escuchar(alCambiar: (sesion: Sesion | null) => void): () => void;
  cerrar(): Promise<void>;
  /**
   * «Probar como usuario» y «Probar como admin». Con Supabase: POST /v1/demo/sesion y setSession.
   * En modo mocks: la sesión simulada. Lanza DemoNoDisponible si no se pudo; sin esta función, la demo no está.
   */
  entrarDemo?: (rol: Rol) => Promise<void>;
  /**
   * Al abrir la app: espera a que Supabase lea el regreso de Google o Microsoft (PKCE), limpia ?code= y ?error=
   * de la URL y devuelve un aviso si ese regreso no terminó en sesión.
   */
  revisarRegreso?: () => Promise<string | null>;
  /** «Entrar con correo», pestaña Entrar. Lanza ErrorCorreo con el motivo; sin esta función, no hay cómo. */
  entrarConCorreo?: (correo: string, clave: string) => Promise<void>;
  /** «Entrar con correo», pestaña Crear cuenta. conSesion = false si Supabase pide confirmar el correo. */
  crearCuenta?: (correo: string, clave: string) => Promise<{ conSesion: boolean }>;
}

function aSesion(s: Session | null): Sesion | null {
  return s ? { usuarioId: s.user.id, token: s.access_token } : null;
}

/** Sesión real: supabase-js la guarda en localStorage y la renueva. `opciones` dice dónde está la API de la demo. */
export function fuenteSupabase(cliente: SupabaseClient, opciones: OpcionesDemo): FuenteSesion {
  return {
    async leer() {
      const { data } = await cliente.auth.getSession();
      return aSesion(data.session);
    },
    escuchar(alCambiar) {
      // Supabase pide no llamar otros métodos suyos dentro de este callback: se pasa la sesión tal cual.
      const { data } = cliente.auth.onAuthStateChange((_evento, s) => alCambiar(aSesion(s)));
      return () => data.subscription.unsubscribe();
    },
    async cerrar() {
      await cliente.auth.signOut({ scope: "local" });
    },
    entrarDemo: (rol) => entrarDemo(cliente.auth, rol, opciones),
    entrarConCorreo: (correo, clave) => entrarConCorreo(cliente.auth, correo, clave),
    crearCuenta: (correo, clave) => crearCuentaConCorreo(cliente.auth, correo, clave),
    async revisarRegreso() {
      // Enlace del correo de confirmación: se verifica aquí, sirve en cualquier navegador y abre la sesión.
      const enlace = enlaceDeCorreo();
      if (enlace) {
        const { data, error } = await cliente.auth.verifyOtp({ token_hash: enlace.tokenHash, type: enlace.tipo });
        quitarParametrosDeRegreso();
        return error || !data.session ? AVISO_ENLACE_VENCIDO : null;
      }
      // initialize() devuelve el resultado de la inicialización que ya corrió (detectSessionInUrl).
      const { error } = await cliente.auth.initialize();
      if (!quitarParametrosDeRegreso()) return null;
      if (error) return AVISO_REGRESO_FALLIDO;
      // Un ?code= sin su verificador (p. ej. abierto en otro navegador) no da error, pero tampoco sesión.
      const { data } = await cliente.auth.getSession();
      return data.session ? null : AVISO_REGRESO_FALLIDO;
    },
  };
}

/** Tokens de la sesión simulada. Los manejadores de MSW los leen para saber el rol. */
export const TOKEN_SIMULADO = { usuario: "simulado-usuario", admin: "simulado-admin" } as const satisfies Record<Rol, string>;

export function rolDeTokenSimulado(token: string | null | undefined): Rol | null {
  if (token === TOKEN_SIMULADO.usuario) return "usuario";
  if (token === TOKEN_SIMULADO.admin) return "admin";
  return null;
}

const CLAVE_SIMULADA = "cuidadores-play:sesion-simulada";

/** Sesión de mentiras para el modo mocks: guarda el rol elegido en localStorage. */
export function fuenteSimulada(almacen: () => Storage = () => window.localStorage): FuenteSesion {
  const oyentes = new Set<(sesion: Sesion | null) => void>();

  const actual = (): Sesion | null => {
    const rol = almacen().getItem(CLAVE_SIMULADA);
    if (rol !== "usuario" && rol !== "admin") return null;
    return { usuarioId: TOKEN_SIMULADO[rol], token: TOKEN_SIMULADO[rol] };
  };
  const avisar = () => {
    const sesion = actual();
    oyentes.forEach((oyente) => oyente(sesion));
  };

  return {
    leer: async () => actual(),
    escuchar(alCambiar) {
      oyentes.add(alCambiar);
      return () => {
        oyentes.delete(alCambiar);
      };
    },
    async cerrar() {
      almacen().removeItem(CLAVE_SIMULADA);
      avisar();
    },
    async entrarDemo(rol) {
      almacen().setItem(CLAVE_SIMULADA, rol);
      avisar();
    },
    // En modo mocks, entrar y crear cuenta con correo siempre salen bien y abren la sesión de usuario.
    async entrarConCorreo() {
      almacen().setItem(CLAVE_SIMULADA, "usuario");
      avisar();
    },
    async crearCuenta() {
      almacen().setItem(CLAVE_SIMULADA, "usuario");
      avisar();
      return { conSesion: true };
    },
  };
}

/** Sin Supabase configurado y sin mocks: nadie puede entrar. */
export const fuenteVacia: FuenteSesion = {
  leer: async () => null,
  escuchar: () => () => {},
  cerrar: async () => {},
};

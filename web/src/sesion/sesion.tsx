import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { ErrorApi, type ClienteApi } from "../lib/api";
import type { EstadoJuego, Perfil, Rol, Yo } from "../lib/tipos";
import type { FuenteSesion } from "./fuentes";

/** cargando: aún no se sabe · fuera: nadie ha entrado · dentro: hay perfil · error: la API no respondió bien. */
export type EstadoSesion = "cargando" | "fuera" | "dentro" | "error";

export type ValorSesion = {
  estado: EstadoSesion;
  perfil: Perfil | null;
  /** null para un admin o mientras no hay perfil. */
  juego: EstadoJuego | null;
  error: ErrorApi | null;
  /** Cliente de la API con el token de esta sesión. Las páginas lo usan con React Query. */
  api: ClienteApi;
  cerrarSesion: () => Promise<void>;
  reintentar: () => void;
  /** «Probar como usuario» y «Probar como admin». Lanza DemoNoDisponible si falla; undefined si no hay cómo. */
  entrarDemo?: (rol: Rol) => Promise<void>;
  /** Ingreso y registro con correo y contraseña. Lanzan ErrorCorreo; undefined si no hay cómo. */
  entrarConCorreo?: (correo: string, clave: string) => Promise<void>;
  crearCuenta?: (correo: string, clave: string) => Promise<{ conSesion: boolean }>;
  /** Por qué se cerró la sesión sin que la persona lo pidiera (p. ej. «Tu cuenta todavía no tiene perfil»). Lo muestra /ingresar. */
  aviso?: string | null;
  descartarAviso?: () => void;
};

export const ContextoSesion = createContext<ValorSesion | null>(null);

export const CLAVE_YO = "yo";

const ERROR_DESCONOCIDO = new ErrorApi("INESPERADO", "No pudimos cargar tu cuenta.", true, 0);

const ROLES: readonly unknown[] = ["usuario", "admin"] satisfies Rol[];

/** Evita tomar por perfil algo que no lo es (p. ej. el index.html si VITE_API_URL apunta mal). */
function esYo(datos: unknown): datos is Yo {
  if (typeof datos !== "object" || datos === null) return false;
  const { perfil } = datos as { perfil?: unknown };
  return typeof perfil === "object" && perfil !== null && ROLES.includes((perfil as { rol?: unknown }).rol);
}

type Props = { fuente: FuenteSesion; api: ClienteApi; children: ReactNode };

/** Obtiene la sesión, pide GET /v1/yo con React Query y expone perfil, juego y cerrarSesion. */
export function ProveedorSesion({ fuente, api, children }: Props) {
  const clienteQuery = useQueryClient();
  // undefined: todavía no sabemos si hay sesión.
  const [usuarioId, setUsuarioId] = useState<string | null | undefined>(undefined);
  const [aviso, setAviso] = useState<string | null>(null);

  useEffect(() => {
    let vigente = true;
    fuente.leer().then(
      (s) => vigente && setUsuarioId(s?.usuarioId ?? null),
      () => vigente && setUsuarioId(null),
    );
    fuente.revisarRegreso?.().then(
      (a) => vigente && a && setAviso(a),
      () => {},
    );
    const dejarDeEscuchar = fuente.escuchar((s) => setUsuarioId(s?.usuarioId ?? null));
    return () => {
      vigente = false;
      dejarDeEscuchar();
    };
  }, [fuente]);

  const yo = useQuery({
    queryKey: [CLAVE_YO, usuarioId],
    queryFn: async () => {
      const datos = await api.get<unknown>("/v1/yo");
      if (!esYo(datos)) throw ERROR_DESCONOCIDO;
      return datos;
    },
    enabled: Boolean(usuarioId),
    staleTime: 60_000,
    retry: (intentos, error) => error instanceof ErrorApi && error.reintentable && intentos < 2,
  });

  const salir = useCallback(async () => {
    try {
      await fuente.cerrar();
    } finally {
      setUsuarioId(null);
      // No deja el perfil de quien salió en la caché: la próxima sesión vuelve a pedir /v1/yo.
      clienteQuery.removeQueries({ queryKey: [CLAVE_YO] });
    }
  }, [fuente, clienteQuery]);

  // Si la API dice que el token no vale o que la cuenta no tiene perfil (401), se cierra la sesión de Supabase,
  // se guarda el mensaje para /ingresar y las guardas mandan allá.
  const errorNoAutenticado = yo.error instanceof ErrorApi && yo.error.codigo === "NO_AUTENTICADO" ? yo.error : null;
  useEffect(() => {
    if (!errorNoAutenticado) return;
    setAviso(errorNoAutenticado.message);
    void salir();
  }, [errorNoAutenticado, salir]);

  const cerrarSesion = useCallback(async () => {
    setAviso(null);
    await salir();
  }, [salir]);

  const descartarAviso = useCallback(() => setAviso(null), []);

  const { refetch } = yo;
  const reintentar = useCallback(() => void refetch(), [refetch]);

  const valor = useMemo<ValorSesion>(() => {
    let estado: EstadoSesion;
    if (usuarioId === undefined) estado = "cargando";
    else if (usuarioId === null || errorNoAutenticado) estado = "fuera";
    else if (yo.data) estado = "dentro";
    else if (yo.isError) estado = "error";
    else estado = "cargando";

    const dentro = estado === "dentro" && yo.data;
    return {
      estado,
      perfil: dentro ? yo.data.perfil : null,
      juego: dentro ? yo.data.juego : null,
      error: estado === "error" ? (yo.error instanceof ErrorApi ? yo.error : ERROR_DESCONOCIDO) : null,
      api,
      cerrarSesion,
      reintentar,
      entrarDemo: fuente.entrarDemo,
      entrarConCorreo: fuente.entrarConCorreo,
      crearCuenta: fuente.crearCuenta,
      aviso,
      descartarAviso,
    };
  }, [usuarioId, errorNoAutenticado, yo.data, yo.isError, yo.error, api, cerrarSesion, reintentar, fuente, aviso, descartarAviso]);

  return <ContextoSesion.Provider value={valor}>{children}</ContextoSesion.Provider>;
}

export function useSesion(): ValorSesion {
  const valor = useContext(ContextoSesion);
  if (!valor) throw new Error("useSesion se usa dentro de <ProveedorSesion>.");
  return valor;
}

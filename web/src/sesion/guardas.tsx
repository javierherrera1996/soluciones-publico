import { Navigate, Outlet } from "react-router";
import { PantallaCarga, PantallaError } from "../componentes/PantallaEstado";
import type { Rol } from "../lib/tipos";
import { destinoGuarda, rutaInicial } from "./rutas";
import { useSesion } from "./sesion";

/** Deja pasar solo al rol indicado; los demás van a su ruta inicial y quien no ha entrado, a /ingresar. */
export function GuardaRol({ rol }: { rol: Rol }) {
  const { estado, perfil } = useSesion();
  if (estado === "cargando") return <PantallaCarga />;
  if (estado === "error") return <PantallaError />;
  const destino = destinoGuarda(perfil, rol);
  return destino ? <Navigate to={destino} replace /> : <Outlet />;
}

/** Para /ingresar: quien ya entró va a su ruta inicial. */
export function GuardaInvitado() {
  const { estado, perfil } = useSesion();
  if (estado === "cargando") return <PantallaCarga />;
  if (estado === "error") return <PantallaError />;
  return estado === "dentro" ? <Navigate to={rutaInicial(perfil)} replace /> : <Outlet />;
}

/** Para / y rutas desconocidas. Supabase vuelve aquí después de Google o Microsoft. */
export function RedireccionInicial() {
  const { estado, perfil } = useSesion();
  if (estado === "cargando") return <PantallaCarga />;
  if (estado === "error") return <PantallaError />;
  return <Navigate to={rutaInicial(perfil)} replace />;
}

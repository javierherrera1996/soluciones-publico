import { Outlet } from "react-router";
import { useSesion } from "../sesion/sesion";
import { ajustesBienvenida } from "./almacen";
import { Bienvenida } from "./Bienvenida";
import { useBienvenida } from "./useBienvenida";

/**
 * Ruta envolvente de las pantallas del usuario: la primera vez que alguien entra como usuario muestra la bienvenida
 * en lugar de la pantalla pedida. Al terminar o saltar, sigue a esa pantalla (en /sesion, el arranque directo al
 * primer juego ocurre después). El admin nunca la ve.
 */
export function PuertaBienvenida() {
  const { perfil } = useSesion();
  const datos = useBienvenida(perfil?.id ?? "");
  const mostrar = ajustesBienvenida.activa && perfil?.rol === "usuario" && !datos.visto;
  return mostrar && perfil ? <Bienvenida perfil={perfil} /> : <Outlet />;
}

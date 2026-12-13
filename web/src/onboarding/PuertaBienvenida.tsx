import { Outlet } from "react-router";
import { useSesion } from "../sesion/sesion";
import { ajustesBienvenida } from "./almacen";
import { Bienvenida } from "./Bienvenida";
import { useRegistro } from "./registro";
import { useBienvenida } from "./useBienvenida";

/**
 * Ruta envolvente de las pantallas del usuario: mientras su registro (GET /v1/yo/registro) esté pendiente, muestra la
 * bienvenida en lugar de la pantalla pedida, salvo que en esta visita haya elegido «Ahora no». Al terminar, sigue a
 * esa pantalla. Si la API no responde, no bloquea nada. El admin nunca la ve.
 */
export function PuertaBienvenida() {
  const { perfil } = useSesion();
  const datos = useBienvenida(perfil?.id ?? "");
  const registro = useRegistro();
  const pendiente = registro.data ? !registro.data.registro_completo || datos.forzada : false;
  const mostrar = ajustesBienvenida.activa && perfil?.rol === "usuario" && !datos.pospuesta && pendiente;
  return mostrar && perfil && registro.data ? (
    <Bienvenida key={datos.forzada ? "forzada" : "normal"} perfil={perfil} registro={registro.data} />
  ) : (
    <Outlet />
  );
}

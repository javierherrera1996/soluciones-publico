import { useMemo, useSyncExternalStore } from "react";
import { claveBienvenida, escucharBienvenida, leerBienvenida, type DatosBienvenida } from "./almacen";

/** Lo guardado de la bienvenida para `usuarioId`; se actualiza al guardar o al reiniciar desde Perfil. */
export function useBienvenida(usuarioId: string): DatosBienvenida {
  const crudo = useSyncExternalStore(escucharBienvenida, () => {
    try {
      return usuarioId ? localStorage.getItem(claveBienvenida(usuarioId)) : null;
    } catch {
      return null;
    }
  });
  // `crudo` cambia cuando cambia lo guardado: es la señal para volver a leer.
  return useMemo(() => leerBienvenida(usuarioId), [usuarioId, crudo]);
}

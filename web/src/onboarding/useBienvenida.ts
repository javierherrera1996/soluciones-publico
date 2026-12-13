import { useMemo, useSyncExternalStore } from "react";
import { escucharBienvenida, firmaBienvenida, leerBienvenida, type DatosBienvenida } from "./almacen";

/** El estado local de la bienvenida para `usuarioId`; se actualiza al terminar, posponer o reiniciar. */
export function useBienvenida(usuarioId: string): DatosBienvenida {
  const firma = useSyncExternalStore(escucharBienvenida, () => (usuarioId ? firmaBienvenida(usuarioId) : ""));
  // `firma` cambia cuando cambia lo guardado: es la señal para volver a leer.
  return useMemo(() => leerBienvenida(usuarioId), [usuarioId, firma]);
}

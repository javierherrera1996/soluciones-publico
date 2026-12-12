import { useEffect, useState } from "react";

/** Devuelve `valor` cuando lleva `espera` ms sin cambiar (para no pedir a la API en cada tecla). */
export function useDiferido<T>(valor: T, espera = 300): T {
  const [diferido, setDiferido] = useState(valor);
  useEffect(() => {
    const temporizador = setTimeout(() => setDiferido(valor), espera);
    return () => clearTimeout(temporizador);
  }, [valor, espera]);
  return diferido;
}

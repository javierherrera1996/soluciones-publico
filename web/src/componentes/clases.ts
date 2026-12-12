/** Une nombres de clase y descarta los vacíos: clases("boton", activo && "activo"). */
export function clases(...nombres: Array<string | false | null | undefined>): string {
  return nombres.filter(Boolean).join(" ");
}

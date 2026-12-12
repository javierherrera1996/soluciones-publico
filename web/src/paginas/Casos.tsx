import { EnConstruccion } from "./EnConstruccion";

/** A3 · Casos (admin). Llega en el sprint 2 (GET /v1/admin/casos). */
export function Casos() {
  return (
    <EnConstruccion
      titulo="Casos"
      descripcion="Aquí vas a ver los casos de práctica con su canal, habilidad, dificultad y cuántas veces se han usado."
    />
  );
}

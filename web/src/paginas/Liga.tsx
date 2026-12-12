import { EnConstruccion } from "./EnConstruccion";

/** 04 · Liga (usuario). Llega en el sprint 2 (GET /v1/liga). */
export function Liga() {
  return (
    <EnConstruccion
      titulo="Liga"
      descripcion="Aquí vas a ver tu liga de la semana, tu posición y cuánto XP te falta para subir."
    />
  );
}

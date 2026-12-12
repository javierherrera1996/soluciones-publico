import { iniciales } from "../lib/nombres";
import "./componentes.css";

type Props = { nombre: string | null; correo?: string; tamano?: number };

/** Círculo con las iniciales. Es decorativo: el nombre siempre aparece al lado. */
export function Avatar({ nombre, correo, tamano = 40 }: Props) {
  return (
    <span className="avatar" aria-hidden="true" style={{ width: tamano, height: tamano, fontSize: tamano * 0.4 }}>
      {iniciales(nombre, correo)}
    </span>
  );
}

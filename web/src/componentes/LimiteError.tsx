import { Component, type ReactNode } from "react";
import { Boton } from "./Boton";
import { EstadoError } from "./EstadoSeccion";

type Props = {
  children: ReactNode;
  titulo?: string;
  /** Si llega, debajo del aviso aparece «Volver al inicio». */
  alVolver?: () => void;
};

type Estado = { error: Error | null };

/**
 * Si una parte de la pantalla falla al pintarse (p. ej. la API manda algo fuera del contrato),
 * muestra un aviso en español en esa parte en vez de dejar la pantalla en blanco.
 */
export class LimiteError extends Component<Props, Estado> {
  override state: Estado = { error: null };

  // React ya deja el error en la consola (onCaughtError); aquí solo se cambia lo que se pinta.
  static getDerivedStateFromError(error: Error): Estado {
    return { error };
  }

  private reintentar = () => this.setState({ error: null });

  override render() {
    if (!this.state.error) return this.props.children;
    const { titulo = "Algo salió mal en esta parte", alVolver } = this.props;
    return (
      <div style={{ display: "grid", gap: 12 }}>
        <EstadoError
          titulo={titulo}
          mensaje="Intenta de nuevo. Si vuelve a pasar, recarga la página."
          alReintentar={this.reintentar}
        />
        {alVolver && (
          <div className="estado-seccion-acciones">
            <Boton variante="secundario" onClick={alVolver}>
              Volver al inicio
            </Boton>
          </div>
        )}
      </div>
    );
  }
}

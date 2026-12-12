import { Boton } from "../componentes/Boton";
import { Tarjeta } from "../componentes/Tarjeta";
import type { EstadoJuego } from "../lib/tipos";
import { useRefrescarPractica } from "./consultas";
import { CifraRacha, TarjetaMeta, useFocoAlMontar } from "./piezas";
import { dias, textoRacha } from "./textos";
import "./practica.css";

type Props = {
  /** Racha al empezar el reto. */
  rachaAntes: number;
  /** EstadoJuego que devolvió la autoevaluación. */
  estado: EstadoJuego;
  alVolver: () => void;
};

function mensajeRacha(antes: number, nueva: number): string {
  if (nueva > antes) return `¡Tu racha subió a ${dias(nueva)}! Vuelve mañana para seguir sumando.`;
  if (nueva < antes) return "Empezaste una racha nueva. Vuelve mañana para que crezca.";
  return "Hoy ya habías sumado a tu racha. ¡Buen trabajo practicando otra vez!";
}

/** Cierre del reto: logro con la racha nueva (animada si subió) y «Volver al inicio», que refresca juego y caso. */
export function PasoLogro({ rachaAntes, estado, alVolver }: Props) {
  const tituloRef = useFocoAlMontar<HTMLHeadingElement>();
  const refrescar = useRefrescarPractica();

  function volver() {
    refrescar();
    alVolver();
  }

  return (
    <div className="paso logro">
      <Tarjeta tono="naranja" className="logro-tarjeta" aria-labelledby="logro-titulo">
        <p className="paso-etiqueta">Reto del día · Completado</p>
        <h1 id="logro-titulo" ref={tituloRef} tabIndex={-1} className="practica-foco">
          ¡Reto completado!
        </h1>
        <CifraRacha antes={rachaAntes} nueva={estado.racha} />
        <p className="logro-dias">{textoRacha(estado.racha)}</p>
        <p className="logro-mensaje">{mensajeRacha(rachaAntes, estado.racha)}</p>
      </Tarjeta>
      <TarjetaMeta juego={estado} />
      <div className="paso-acciones">
        <Boton onClick={volver}>Volver al inicio</Boton>
      </div>
    </div>
  );
}

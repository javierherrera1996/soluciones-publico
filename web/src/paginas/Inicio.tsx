import { useState } from "react";
import { LimiteError } from "../componentes/LimiteError";
import { Pill } from "../componentes/Pill";
import type { EstadoJuego } from "../lib/tipos";
import { nombreDePila } from "../lib/nombres";
import { PasoAutoevaluacion } from "../practica/PasoAutoevaluacion";
import { PasoLogro } from "../practica/PasoLogro";
import { PasoReto } from "../practica/PasoReto";
import { TableroInicio } from "../practica/TableroInicio";
import { useFocoAlMontar } from "../practica/piezas";
import type { Caso, RespuestaCreada } from "../practica/tipos";
import { useSesion } from "../sesion/sesion";
import "./paginas.css";

/**
 * Pasos del reto del día dentro de /inicio (sin rutas nuevas). `rachaAntes` es la racha al empezar:
 * con ella el logro sabe si la racha subió.
 */
type Flujo =
  | { paso: "inicio"; enfocar: boolean }
  | { paso: "reto"; caso: Caso; rachaAntes: number }
  | { paso: "autoevaluacion"; caso: Caso; rachaAntes: number; texto: string; creada: RespuestaCreada }
  | { paso: "logro"; rachaAntes: number; estado: EstadoJuego };

/** 01 · Inicio (usuario) y el flujo de práctica: reto (02), autoevaluación (03a) y logro. */
export function Inicio() {
  const [flujo, setFlujo] = useState<Flujo>({ paso: "inicio", enfocar: false });
  const volver = () => setFlujo({ paso: "inicio", enfocar: true });

  switch (flujo.paso) {
    case "inicio":
      return (
        <VistaInicio
          enfocar={flujo.enfocar}
          alEmpezar={(caso, rachaAntes) => setFlujo({ paso: "reto", caso, rachaAntes })}
        />
      );
    case "reto":
      return (
        <LimiteError key="reto" titulo="No pudimos mostrar el reto" alVolver={volver}>
          <PasoReto
            caso={flujo.caso}
            alSalir={volver}
            alEnviar={(texto, creada) => setFlujo({ ...flujo, paso: "autoevaluacion", texto, creada })}
          />
        </LimiteError>
      );
    case "autoevaluacion":
      return (
        <LimiteError key="autoevaluacion" titulo="No pudimos mostrar la autoevaluación" alVolver={volver}>
          <PasoAutoevaluacion
            texto={flujo.texto}
            creada={flujo.creada}
            alSalir={volver}
            alGuardar={(estado) => setFlujo({ paso: "logro", rachaAntes: flujo.rachaAntes, estado })}
          />
        </LimiteError>
      );
    case "logro":
      return (
        <LimiteError key="logro" titulo="No pudimos mostrar tu logro" alVolver={volver}>
          <PasoLogro rachaAntes={flujo.rachaAntes} estado={flujo.estado} alVolver={volver} />
        </LimiteError>
      );
  }
}

type PropsVista = { enfocar: boolean; alEmpezar: (caso: Caso, rachaAntes: number) => void };

/** Saludo con el nombre de pila y la racha (GET /v1/yo); el tablero pide GET /v1/juego y el caso siguiente. */
function VistaInicio({ enfocar, alEmpezar }: PropsVista) {
  const { perfil, juego } = useSesion();
  const tituloRef = useFocoAlMontar<HTMLHeadingElement>(enfocar);
  const racha = juego?.racha ?? 0;

  return (
    <div className="pagina">
      <header className="pagina-encabezado">
        <h1 ref={tituloRef} tabIndex={-1} className="practica-foco">
          Hola, {nombreDePila(perfil?.nombre, perfil?.correo)}
        </h1>
        <Pill color="naranja">Racha {racha}</Pill>
      </header>
      <LimiteError titulo="No pudimos mostrar tu inicio">
        <TableroInicio alEmpezar={alEmpezar} />
      </LimiteError>
    </div>
  );
}

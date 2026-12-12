import { Boton } from "../componentes/Boton";
import { EstadoCargando, EstadoError } from "../componentes/EstadoSeccion";
import { Pill } from "../componentes/Pill";
import { Tarjeta } from "../componentes/Tarjeta";
import { ErrorApi, MENSAJE_INESPERADO } from "../lib/api";
import { useCasoSiguiente, useJuego } from "./consultas";
import { TarjetaMeta } from "./piezas";
import { formatoNumero, nombreCanal, nombreHabilidad, textoRacha } from "./textos";
import type { Caso } from "./tipos";
import "./practica.css";

const mensajeDe = (error: unknown) => (error instanceof Error ? error.message : MENSAJE_INESPERADO);

type Props = { alEmpezar: (caso: Caso, rachaAntes: number) => void };

/** 01 · Inicio: racha, reto del día con «Empezar» y meta diaria (GET /v1/juego y GET /v1/casos/siguiente). */
export function TableroInicio({ alEmpezar }: Props) {
  const juego = useJuego();

  if (juego.isPending) return <EstadoCargando texto="Cargando tu racha…" />;
  if (juego.isError) {
    return (
      <EstadoError
        titulo="No pudimos cargar tu racha"
        mensaje={mensajeDe(juego.error)}
        alReintentar={() => void juego.refetch()}
        reintentando={juego.isFetching}
      />
    );
  }

  const { racha } = juego.data;
  return (
    <div className="tablero">
      <div className="tablero-fila">
        <Tarjeta className="tarjeta-racha" aria-label={`Racha de ${racha === 1 ? "1 día" : `${racha} días`}`}>
          <p className="racha-cifra">{formatoNumero(racha)}</p>
          <p className="secundario">{textoRacha(racha)}</p>
        </Tarjeta>
        <TarjetaRetoDelDia alEmpezar={(caso) => alEmpezar(caso, racha)} />
      </div>
      <TarjetaMeta juego={juego.data} />
    </div>
  );
}

function TarjetaRetoDelDia({ alEmpezar }: { alEmpezar: (caso: Caso) => void }) {
  const caso = useCasoSiguiente();

  let contenido;
  if (caso.isPending) {
    contenido = <EstadoCargando texto="Buscando tu reto…" />;
  } else if (caso.isError) {
    const sinCasos = caso.error instanceof ErrorApi && caso.error.codigo === "NO_ENCONTRADO";
    contenido = sinCasos ? (
      <p>Por ahora no hay un reto nuevo para ti. Vuelve más tarde.</p>
    ) : (
      <EstadoError
        titulo="No pudimos traer tu reto"
        mensaje={mensajeDe(caso.error)}
        alReintentar={() => void caso.refetch()}
        reintentando={caso.isFetching}
      />
    );
  } else {
    const { titulo, canal, habilidades } = caso.data;
    contenido = (
      <>
        <p className="reto-del-dia-titulo">{titulo}</p>
        <ul className="pills" aria-label="Del caso">
          <li>
            <Pill color="azul">{nombreCanal(canal)}</Pill>
          </li>
          {habilidades.map((h) => (
            <li key={h}>
              <Pill>{nombreHabilidad(h)}</Pill>
            </li>
          ))}
        </ul>
        <Boton className="reto-del-dia-boton" onClick={() => alEmpezar(caso.data)}>
          Empezar
        </Boton>
      </>
    );
  }

  return (
    <Tarjeta tono="azul" className="reto-del-dia" aria-labelledby="reto-del-dia-titulo">
      <h2 id="reto-del-dia-titulo">Reto del día</h2>
      {contenido}
    </Tarjeta>
  );
}

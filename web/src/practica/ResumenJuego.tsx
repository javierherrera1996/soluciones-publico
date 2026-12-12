import { EstadoCargando, EstadoError } from "../componentes/EstadoSeccion";
import { Tarjeta } from "../componentes/Tarjeta";
import { MENSAJE_INESPERADO } from "../lib/api";
import { useJuego } from "./consultas";
import { dias, formatoNumero, nombreLiga } from "./textos";
import "./practica.css";

/** 07 · Perfil: racha y XP (GET /v1/juego). El dominio por habilidad llega en sprints siguientes. */
export function ResumenJuego() {
  const juego = useJuego();

  let contenido;
  if (juego.isPending) contenido = <EstadoCargando texto="Cargando tu progreso…" />;
  else if (juego.isError) {
    contenido = (
      <EstadoError
        titulo="No pudimos cargar tu progreso"
        mensaje={juego.error instanceof Error ? juego.error.message : MENSAJE_INESPERADO}
        alReintentar={() => void juego.refetch()}
        reintentando={juego.isFetching}
      />
    );
  } else {
    const { racha, xp_total, xp_semana, liga } = juego.data;
    contenido = (
      <dl className="resumen">
        <div className="resumen-dato resumen-racha">
          <dt>Racha</dt>
          <dd>{dias(racha)}</dd>
        </div>
        <div className="resumen-dato">
          <dt>XP total</dt>
          <dd>{formatoNumero(xp_total)} XP</dd>
        </div>
        <div className="resumen-dato">
          <dt>XP de la semana</dt>
          <dd>{formatoNumero(xp_semana)} XP</dd>
        </div>
        <div className="resumen-dato resumen-liga">
          <dt>Liga</dt>
          <dd>{nombreLiga(liga)}</dd>
        </div>
      </dl>
    );
  }

  return (
    <Tarjeta aria-labelledby="resumen-juego-titulo">
      <h2 id="resumen-juego-titulo">Tu progreso</h2>
      {contenido}
    </Tarjeta>
  );
}

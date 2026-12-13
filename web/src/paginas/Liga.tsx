import { QueryClientContext } from "@tanstack/react-query";
import { PestanasProgreso } from "../progreso/PestanasProgreso";
import { useContext } from "react";
import { Link } from "react-router";
import { EstadoError, EstadoVacio } from "../componentes/EstadoSeccion";
import { Esqueleto } from "../componentes/esqueleto/Esqueleto";
import { Pill } from "../componentes/Pill";
import { Tarjeta } from "../componentes/Tarjeta";
import { useCambiarPreferenciaLiga, useGamificacion, useLiga } from "../gamificacion/consultas";
import { EncuestaSatisfaccion } from "../gamificacion/Encuesta";
import { MetaDiaria } from "../gamificacion/MetaDiaria";
import { Racha } from "../gamificacion/Racha";
import { NOMBRE_DIVISION, type GamificacionEstado, type LigaSemanal } from "../gamificacion/tipos";
import { divisionVecina, PillDivision, TablaLiga, textoCierre } from "../liga/TablaLiga";
import { FiguraEstiramiento } from "../pausa/Figuras";
import "../liga/liga.css";
import "./paginas.css";

/** 04 · Liga (usuario): mi semana (racha, XP, nivel, meta) y el grupo de 20 con ascenso y descenso (HAC-41). */
export function Liga() {
  // Sin React Query (pruebas de las guardas de rutas) solo va el título.
  return useContext(QueryClientContext) ? <PaginaLiga /> : <h1>Liga de la semana</h1>;
}

function PaginaLiga() {
  const estado = useGamificacion();
  const liga = useLiga();

  return (
    <div className="pagina">
      <PestanasProgreso />
      <div className="pagina-encabezado">
        <h1>Liga de la semana</h1>
        {liga.data?.participa && liga.data.division && <PillDivision division={liga.data.division} />}
      </div>

      <div className="liga-columnas">
        <div>
          {liga.isPending ? (
            <Esqueleto texto="Armando tu grupo…" forma="lista" cuantos={5} />
          ) : liga.isError ? (
            <EstadoError
              titulo="No pudimos traer la liga"
              mensaje={liga.error instanceof Error ? liga.error.message : "Intenta de nuevo."}
              alReintentar={() => void liga.refetch()}
              reintentando={liga.isFetching}
            />
          ) : (
            <Grupo liga={liga.data} />
          )}
        </div>
        <div>
          {estado.data && <MiSemana estado={estado.data} />}
          <EncuestaSatisfaccion />
          {liga.data && <Preferencia participa={liga.data.participa} />}
          <Tarjeta tono="verde">
            <Link to="/pausa" className="liga-pausa">
              <FiguraEstiramiento lado={64} />
              <span>
                <strong>Pausa activa · 1 minuto</strong>
                <span className="secundario" style={{ display: "block" }}>
                  Respira y estira. Cuidarme para cuidar.
                </span>
              </span>
            </Link>
          </Tarjeta>
        </div>
      </div>
    </div>
  );
}

function MiSemana({ estado }: { estado: GamificacionEstado }) {
  const { racha, nivel } = estado;
  return (
    <Tarjeta className="liga-resumen" aria-labelledby="mi-semana">
      <h2 id="mi-semana">Tu semana</h2>
      <div className="liga-cifras">
        <Racha
          dias={racha.dias}
          practicoHoy={racha.practico_hoy}
          tamano="grande"
          detalle={racha.practico_hoy ? `Récord: ${racha.record}` : racha.dias > 0 ? "Practica hoy para seguirla" : "Practica hoy para empezarla"}
        />
        <span className="liga-cifra">
          <strong>{estado.xp_semana}</strong>
          <span>XP esta semana</span>
        </span>
        <span className="liga-cifra">
          <strong>{nivel.numero}</strong>
          <span>nivel · {estado.xp_total} XP en total</span>
        </span>
      </div>
      <MetaDiaria meta={estado.meta_diaria} />
    </Tarjeta>
  );
}

function Grupo({ liga }: { liga: LigaSemanal }) {
  if (!liga.participa || !liga.division) {
    return (
      <EstadoVacio titulo="No apareces en la liga">
        <p>Así lo decidiste: nadie ve tu alias ni tu XP. Tu racha y tu XP siguen contando para ti.</p>
      </EstadoVacio>
    );
  }
  const arriba = divisionVecina(liga.division, 1);
  const abajo = divisionVecina(liga.division, -1);
  const reglas = [
    liga.cupos.suben > 0 && arriba && `Los ${liga.cupos.suben} primeros suben a ${NOMBRE_DIVISION[arriba]}.`,
    liga.cupos.bajan > 0 && abajo && `Los ${liga.cupos.bajan} últimos bajan a ${NOMBRE_DIVISION[abajo]}.`,
  ].filter(Boolean);
  const yo = liga.jugadores.find((j) => j.soy_yo);
  return (
    <Tarjeta aria-labelledby="titulo-grupo">
      <div className="liga-grupo-cabeza">
        <h2 id="titulo-grupo">Tu grupo</h2>
        <span className="secundario">
          {liga.jugadores.length} jugadores · {textoCierre(liga.cierra)}
        </span>
      </div>
      {yo && (
        <p>
          Vas de <strong>{yo.posicion}.º</strong> con <strong>{yo.xp_semana} XP</strong>.
          {yo.zona === "sube" && " Si la semana cerrara hoy, subirías."}
          {yo.zona === "baja" && " Practica un poco para salir de la zona de descenso."}
        </p>
      )}
      {liga.anterior && <Anterior anterior={liga.anterior} />}
      <p className="secundario">{reglas.join(" ") || "Gana XP practicando: cada juego, pregunta y caso cuenta."}</p>
      <TablaLiga liga={liga} />
      {liga.hay_sinteticos && (
        <p className="secundario">
          <Pill>jugador de ejemplo</Pill> Son jugadores inventados para la demostración: completan el grupo mientras
          llegan más personas.
        </p>
      )}
    </Tarjeta>
  );
}

function Anterior({ anterior }: { anterior: NonNullable<LigaSemanal["anterior"]> }) {
  const donde = `Liga ${NOMBRE_DIVISION[anterior.division]}`;
  const puesto = anterior.posicion ? `de ${anterior.posicion}.º en ${donde}` : `en ${donde}`;
  const texto =
    anterior.resultado === "sube"
      ? `La semana pasada quedaste ${puesto} y subiste. ¡Bien!`
      : anterior.resultado === "baja"
        ? `La semana pasada quedaste ${puesto} y bajaste. Esta semana es otra oportunidad.`
        : `La semana pasada quedaste ${puesto} y te mantuviste.`;
  return <p className="secundario">{texto}</p>;
}

function Preferencia({ participa }: { participa: boolean }) {
  const cambiar = useCambiarPreferenciaLiga();
  return (
    <Tarjeta aria-labelledby="titulo-preferencia">
      <h2 id="titulo-preferencia">¿Apareces en la liga?</h2>
      <label className="liga-interruptor">
        <input
          type="checkbox"
          role="switch"
          checked={participa}
          disabled={cambiar.isPending}
          onChange={(e) => cambiar.mutate({ en_liga: e.target.checked })}
        />
        <span>
          <strong>{participa ? "Sí, aparezco con mi alias" : "No aparezco"}</strong>
          <span className="secundario" style={{ display: "block" }}>
            Tú decides. Si no apareces, nadie ve tu alias ni tu XP y tú no ves el grupo. Puedes volver cuando quieras.
          </span>
        </span>
      </label>
      {cambiar.isError && (
        <p role="alert" className="secundario">
          {cambiar.error.message}
        </p>
      )}
    </Tarjeta>
  );
}

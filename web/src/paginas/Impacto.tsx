import { useState } from "react";
import { Link } from "react-router";
import { ClienteQueryDeRespaldo } from "../admin/ClienteQueryDeRespaldo";
import { Boton } from "../componentes/Boton";
import { EstadoError, EstadoVacio } from "../componentes/EstadoSeccion";
import { Esqueleto } from "../componentes/esqueleto/Esqueleto";
import { Tarjeta } from "../componentes/Tarjeta";
import { ErrorApi, MENSAJE_INESPERADO } from "../lib/api";
import { useSesion } from "../sesion/sesion";
import { descargarCsv, useImpacto } from "../impacto/consultas";
import { MEDIDAS, MEDIDAS_GRAFICA, NOMBRE_CAMPO, NOMBRE_JUEGO, RESULTADOS_TARJETA, entero } from "../impacto/formato";
import { BarrasPorEntidad, Histograma, LEYENDA_RONDAS, Leyenda, LineasSorteo } from "../impacto/graficas";
import {
  ListaGemelos,
  SupuestosYLimites,
  TablaDistribucion,
  TablaIndices,
  TablaTecnica,
  TarjetaEfecto,
  TarjetaInvitacion,
  TarjetaPoder,
} from "../impacto/secciones";
import type { EstimacionLista, Fuente, Medida, PanelImpacto } from "../impacto/tipos";
import "../admin/admin.css";
import "../impacto/impacto.css";
import "./paginas.css";

const FUENTES: Array<{ valor: Fuente; etiqueta: string }> = [
  { valor: "todos", etiqueta: "Todos" },
  { valor: "sinteticos", etiqueta: "Solo sintéticos" },
  { valor: "reales", etiqueta: "Solo reales" },
];

const FECHA = new Intl.DateTimeFormat("es-CO", {
  day: "numeric",
  month: "short",
  year: "numeric",
  hour: "numeric",
  minute: "2-digit",
  timeZone: "America/Bogota",
});

/** A3 · Confianza e impacto (admin): qué pasa con la confianza y la colaboración cuando la gente practica. */
export function Impacto() {
  return (
    <ClienteQueryDeRespaldo>
      <PanelDeImpacto />
    </ClienteQueryDeRespaldo>
  );
}

function PanelDeImpacto() {
  const { api } = useSesion();
  const [fuente, setFuente] = useState<Fuente>("todos");
  const [medida, setMedida] = useState<Medida>("prosocialidad");
  const [descarga, setDescarga] = useState<{ estado: "quieto" | "bajando" | "error"; mensaje?: string }>({ estado: "quieto" });
  const consulta = useImpacto(fuente);
  const panel = consulta.data;

  async function bajarCsv() {
    setDescarga({ estado: "bajando" });
    try {
      await descargarCsv(api, fuente);
      setDescarga({ estado: "quieto" });
    } catch (error) {
      setDescarga({ estado: "error", mensaje: error instanceof ErrorApi ? error.message : MENSAJE_INESPERADO });
    }
  }

  return (
    <div className="pagina impacto">
      <header className="impacto-encabezado">
        <h1>Confianza e impacto</h1>
        <p className="secundario">
          Qué pasa con la confianza y la colaboración entre servidores cuando practican. Solo mostramos grupos de 10
          personas o más.
        </p>
      </header>

      {panel?.datos_sinteticos && <AvisoSinteticos panel={panel} />}

      <div className="impacto-filtros">
        <div className="impacto-filtro" role="group" aria-label="Qué datos ver">
          <span className="etiqueta secundario">Qué datos ver</span>
          <div className="usuarios-pestanas">
            {FUENTES.map((f) => (
              <button
                key={f.valor}
                type="button"
                className={`usuarios-pestana${fuente === f.valor ? " usuarios-pestana-activa" : ""}`}
                aria-pressed={fuente === f.valor}
                onClick={() => setFuente(f.valor)}
              >
                {f.etiqueta}
              </button>
            ))}
          </div>
        </div>
        <label className="impacto-filtro">
          <span className="etiqueta secundario">Medida de las gráficas</span>
          <select className="campo-texto impacto-select" value={medida} onChange={(e) => setMedida(e.target.value as Medida)}>
            {MEDIDAS_GRAFICA.map((m) => (
              <option key={m} value={m}>
                {MEDIDAS[m].nombre}
              </option>
            ))}
          </select>
        </label>
        <div className="impacto-filtro impacto-csv">
          <Boton variante="secundario" onClick={() => void bajarCsv()} disabled={descarga.estado === "bajando" || !panel}>
            {descarga.estado === "bajando" ? "Descargando…" : "Descargar CSV"}
          </Boton>
          {descarga.estado === "error" && (
            <p className="aviso-error" role="alert">
              {descarga.mensaje}
            </p>
          )}
        </div>
      </div>

      {consulta.isError ? (
        <EstadoError
          titulo="No pudimos cargar el panel"
          mensaje={consulta.error instanceof ErrorApi ? consulta.error.message : MENSAJE_INESPERADO}
          alReintentar={() => void consulta.refetch()}
          reintentando={consulta.isFetching}
        />
      ) : !panel ? (
        <Esqueleto texto="Cargando el panel…" forma="tabla" cuantos={5} />
      ) : panel.personas.total === 0 ? (
        <EstadoVacio titulo="Todavía no hay jugadores">
          <p>
            {fuente === "reales"
              ? "Ningún servidor real ha jugado los juegos de confianza. Cuando jueguen, sus resultados aparecen aquí en grupos de 10 o más."
              : "Nadie ha jugado los juegos de confianza todavía."}
          </p>
        </EstadoVacio>
      ) : (
        <div className={`impacto-contenido${consulta.isFetching ? " recargando" : ""}`}>
          <Contenido panel={panel} medida={medida} />
        </div>
      )}
    </div>
  );
}

function AvisoSinteticos({ panel }: { panel: PanelImpacto }) {
  const { total, sinteticas } = panel.personas;
  return (
    <div className="aviso-sinteticos" role="note">
      <span className="aviso-sinteticos-icono" aria-hidden="true">
        !
      </span>
      <div>
        <p className="etiqueta">{panel.aviso ?? "Datos sintéticos de demostración"}</p>
        <p className="aviso-sinteticos-titulo">
          Simulación del diseño con {entero(sinteticas)} jugadores ficticios: muestra que el método recupera un efecto
          conocido. No es evidencia de impacto.
        </p>
        {sinteticas < total && (
          <p>
            Hay {entero(total - sinteticas)} personas reales mezcladas. Para ver solo a las reales, elige «Solo reales».
          </p>
        )}
      </div>
    </div>
  );
}

function Contenido({ panel, medida }: { panel: PanelImpacto; medida: Medida }) {
  const semana8 = (r: string) => panel.estimaciones.find((e) => e.resultado === r && e.ronda === "semana8");
  const atricion8 = panel.atricion.find((a) => a.ronda === "semana8");
  const primera = panel.estimaciones.find(
    (e): e is EstimacionLista => e.ronda === "semana8" && e.estado === "listo" && e.resultado === "prosocialidad",
  );
  const comparacion8 = panel.comparacion.find((c) => c.ronda === "semana8");
  const nombreMedida = MEDIDAS[medida].nombre;
  const campos = Array.from(new Set(panel.distribucion.map((d) => `${d.juego}.${d.campo}`)));

  return (
    <>
      <section className="impacto-seccion" aria-labelledby="impacto-hallazgos">
        <h2 id="impacto-hallazgos">{panel.simulacion ? "Lo que recupera el método en la simulación" : "Efecto de la invitación en la semana 8"}</h2>
        <p className="secundario">
          {entero(panel.personas.total)} personas jugaron. Cada tarjeta dice cuánto cambia el resultado por recibir la
          invitación a practicar (ITT), en puntos de 100.
        </p>
        <div className="impacto-tarjetas">
          {RESULTADOS_TARJETA.map((r) => (
            <TarjetaEfecto key={r} resultado={r} estimacion={semana8(r)} simulacion={panel.simulacion} />
          ))}
          <TarjetaInvitacion estimacion={primera} comparacion={comparacion8} />
          <TarjetaPoder poder={panel.poder} />
        </div>
        <details className="impacto-detalles">
          <summary>Supuestos y límites</summary>
          <SupuestosYLimites atricion={panel.atricion} />
        </details>
        <p className="secundario">
          Los 4 indicadores oficiales del reto están en <Link to="/admin/aprendizaje">Aprendizaje</Link>.
        </p>
      </section>

      <section className="impacto-seccion" aria-labelledby="impacto-entidades">
        <h2 id="impacto-entidades">{nombreMedida} por entidad y ronda</h2>
        <p className="secundario">{MEDIDAS[medida].descripcion} En puntos de 100.</p>
        <Tarjeta>
          <Leyenda items={LEYENDA_RONDAS} />
          <BarrasPorEntidad grupos={panel.indices} medida={medida} />
        </Tarjeta>
      </section>

      <section className="impacto-seccion" aria-labelledby="impacto-sorteo">
        <h2 id="impacto-sorteo">Con invitación y sin invitación</h2>
        <p className="secundario">
          El sorteo dividió a las personas en dos grupos parecidos. Si las líneas se separan, la diferencia viene de
          practicar más. En puntos de 100.
          {atricion8 && !atricion8.z1.pequeno && !atricion8.z0.pequeno &&
            ` Siguieron jugando en la semana 8: ${entero(atricion8.z1.con_ronda)} de ${entero(atricion8.z1.base)} con invitación y ${entero(atricion8.z0.con_ronda)} de ${entero(atricion8.z0.base)} sin invitación.`}
        </p>
        <Tarjeta>
          <LineasSorteo comparacion={panel.comparacion} medida={medida} />
        </Tarjeta>
        <details className="impacto-detalles">
          <summary>Ver estos datos en tabla</summary>
          <TablaIndices grupos={panel.indices} comparacion={panel.comparacion} medida={medida} />
        </details>
      </section>

      <section className="impacto-seccion" aria-labelledby="impacto-decisiones">
        <h2 id="impacto-decisiones">Cómo decidieron en los juegos</h2>
        <p className="secundario">Porcentaje de personas que eligió cada número de fichas (de 0 a 10).</p>
        <Leyenda items={LEYENDA_RONDAS.filter((l) => l.nombre !== "Semana 4")} />
        <div className="impacto-histogramas">
          {campos.map((clave) => {
            const [juego, campo] = clave.split(".") as [keyof typeof NOMBRE_JUEGO, keyof typeof NOMBRE_CAMPO];
            return (
              <Tarjeta key={clave} como="div">
                <Histograma
                  titulo={NOMBRE_JUEGO[juego]}
                  campo={NOMBRE_CAMPO[campo]}
                  distribuciones={panel.distribucion.filter((d) => d.juego === juego && d.campo === campo)}
                />
              </Tarjeta>
            );
          })}
        </div>
        <details className="impacto-detalles">
          <summary>Ver los conteos en tabla</summary>
          <TablaDistribucion distribucion={panel.distribucion} />
        </details>
      </section>

      <section className="impacto-seccion" aria-labelledby="impacto-gemelos">
        <h2 id="impacto-gemelos">Grupos gemelos</h2>
        <p className="secundario">
          Qué entidad o canal se parece más a cada uno en dominio, confianza y práctica. Sirve para aprender de un grupo
          parecido. Nunca comparamos personas.
        </p>
        <div className="impacto-gemelos">
          <ListaGemelos titulo="Por entidad" grupos={panel.gemelos.por_entidad} />
          <ListaGemelos titulo="Por canal de atención" grupos={panel.gemelos.por_canal} />
        </div>
      </section>

      <details className="impacto-detalles impacto-tecnica">
        <summary>Ver la tabla técnica (ITT, 2SLS y primera etapa)</summary>
        <TablaTecnica estimaciones={panel.estimaciones} simulacion={panel.simulacion} />
      </details>

      <p className="secundario impacto-pie">
        Actualizado: {FECHA.format(new Date(panel.generado))}. Ningún dato de este panel identifica a una persona.
      </p>
    </>
  );
}

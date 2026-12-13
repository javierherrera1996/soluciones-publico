import { useState, type ReactNode } from "react";
import { Boton } from "../componentes/Boton";
import { EstadoError } from "../componentes/EstadoSeccion";
import { Esqueleto } from "../componentes/esqueleto/Esqueleto";
import { Pill } from "../componentes/Pill";
import { Tarjeta } from "../componentes/Tarjeta";
import { useDescargarCsv, usePanelAprendizaje } from "../panel/consultas";
import { Barras, Columnas, fechaCorta, GraficaSimulacion, numero, VerDatos } from "../panel/Graficas";
import { IndicadoresOficiales } from "../panel/Indicadores";
import simulacionJson from "../panel/simulacion.json";
import { PEQUENO, type OpcionSinteticos, type PanelAprendizaje, type Simulacion } from "../panel/tipos";
import "../gamificacion/gamificacion.css";
import "../panel/panel.css";
import "./paginas.css";

const simulacion = simulacionJson as Simulacion;

const NOMBRE_DIMENSION = { tecnica: "Técnicas", socioemocional: "Socioemocionales", estrategica: "Estratégicas" } as const;
const NOMBRE_TIPO: Record<string, string> = { rapido: "rápido", decidir: "decidir", producir: "producir", pausa: "pausa" };

const o = (v: number | null, pequeno: boolean, formato: (x: number) => string): string =>
  pequeno || v === null ? PEQUENO : formato(v);
const pct = (v: number) => `${numero(v, v % 1 === 0 ? 0 : 1)} %`;
const prob = (v: number) => numero(v, 2);

/** A · Aprendizaje (admin, HAC-44): solo agregados de 10 personas o más. Incluye la simulación del motor (HAC-43). */
export function Aprendizaje() {
  const [sinteticos, setSinteticos] = useState<OpcionSinteticos>("incluir");
  const panel = usePanelAprendizaje(sinteticos);
  const csv = useDescargarCsv();

  return (
    <div className="pagina aprendizaje">
      <div className="pagina-encabezado">
        <div>
          <h1>Aprendizaje</h1>
          <p className="secundario">Solo cifras de grupos de 10 personas o más. Ningún puntaje sirve para evaluar a nadie.</p>
        </div>
      </div>

      <div className="aprendizaje-filtros">
        <label>
          Datos
          <select value={sinteticos} onChange={(e) => setSinteticos(e.target.value as OpcionSinteticos)}>
            <option value="incluir">Con jugadores sintéticos (demo)</option>
            <option value="excluir">Solo personas reales</option>
          </select>
        </label>
        <Boton variante="secundario" onClick={() => csv.mutate(sinteticos)} disabled={csv.isPending || !panel.data}>
          {csv.isPending ? "Preparando…" : "Descargar CSV"}
        </Boton>
        {csv.isError && (
          <p role="alert" className="secundario">
            No pudimos descargar el CSV. {csv.error.message}
          </p>
        )}
      </div>

      {panel.isPending ? (
        <Esqueleto texto="Calculando el panel…" forma="tabla" cuantos={5} />
      ) : panel.isError ? (
        <EstadoError
          titulo="No pudimos traer el panel"
          mensaje={panel.error.message}
          alReintentar={() => void panel.refetch()}
          reintentando={panel.isFetching}
        />
      ) : (
        <div className={panel.isPlaceholderData ? "aprendizaje-cargando" : undefined} aria-busy={panel.isPlaceholderData}>
          <Contenido p={panel.data} />
        </div>
      )}

      <Tarjeta aria-labelledby="titulo-simulacion" className="aprendizaje-ancho">
        <h2 id="titulo-simulacion">Motor adaptativo contra orden fijo</h2>
        <p className="secundario">
          Simulación con {simulacion.parametros.aprendices} aprendices sintéticos, {simulacion.parametros.sesiones} sesiones
          de {simulacion.parametros.retos_por_sesion} retos y {simulacion.parametros.habilidades} habilidades. Cada uno tiene un
          dominio real oculto; la gráfica muestra qué parte de las habilidades de verdad domina.
        </p>
        <Pill color="naranja">Datos sintéticos de demostración</Pill>
        <div className="aprendizaje-tiles">
          {(["adaptativo", "orden_fijo"] as const).map((clave) => {
            const e = simulacion.estrategias[clave];
            const s = e.sesiones_hasta_dominar;
            return (
              <Tarjeta key={clave} como="div" className="tile">
                <span className="tile-etiqueta">{e.nombre}: sesiones hasta dominar todo (mediana)</span>
                <span className="tile-valor">{s.mediana === null ? "No llega" : numero(s.mediana)}</span>
                <span className="tile-detalle">
                  {pct(s.dominaron_pct)} dominó las {simulacion.parametros.habilidades} · error del BKT {numero(e.error_bkt_final, 3)}
                </span>
              </Tarjeta>
            );
          })}
        </div>
        <GraficaSimulacion simulacion={simulacion} />
        <p>{simulacion.conclusion}</p>
        <VerDatos
          titulo="Habilidades dominadas por sesión"
          columnas={["Sesión", ...(["adaptativo", "orden_fijo"] as const).map((c) => simulacion.estrategias[c].nombre)]}
          filas={simulacion.estrategias.adaptativo.curva.map((p, i) => [
            p.sesion,
            pct(Math.round(p.dominio_real * 1000) / 10),
            pct(Math.round(simulacion.estrategias.orden_fijo.curva[i].dominio_real * 1000) / 10),
          ])}
        />
        <p className="secundario">
          Generada el {simulacion.generado} con <code>api/scripts/simular_aprendices.py</code> (semilla {simulacion.parametros.semilla}).
        </p>
      </Tarjeta>
    </div>
  );
}

function Seccion({ titulo, id, ancho, children }: { titulo: string; id: string; ancho?: boolean; children: ReactNode }) {
  return (
    <Tarjeta aria-labelledby={id} className={ancho ? "aprendizaje-ancho" : undefined}>
      <h2 id={id}>{titulo}</h2>
      {children}
    </Tarjeta>
  );
}

function Contenido({ p }: { p: PanelAprendizaje }) {
  const m = p.uso.activo_mensual;
  const tiles = [
    { etiqueta: "Practican 3 días o más", valor: o(m.habito_pct, m.pequeno, pct), detalle: "en los últimos 7 días" },
    { etiqueta: "Racha media", valor: o(m.racha_media, m.pequeno, (v) => `${numero(v, 1)} días`), detalle: "entre quienes tienen racha" },
  ];
  return (
    <div className="aprendizaje-rejilla">
      {p.sinteticos.aviso && (
        <Tarjeta tono="naranja" className="aprendizaje-ancho" role="note">
          <strong>{p.sinteticos.aviso}</strong>
          <p>
            El panel incluye {numero(p.sinteticos.personas)} jugadores sintéticos, marcados como tales, para que la demo
            tenga grupos de 10 o más. Para ver solo personas reales, cambia «Datos».
          </p>
        </Tarjeta>
      )}

      <IndicadoresOficiales indicadores={p.indicadores} />

      <div className="aprendizaje-tiles aprendizaje-ancho">
        {tiles.map((t) => (
          <Tarjeta key={t.etiqueta} como="div" className="tile">
            <span className="tile-etiqueta">{t.etiqueta}</span>
            <span className={t.valor === PEQUENO ? "pequeno" : "tile-valor"}>{t.valor}</span>
            {t.detalle && t.valor !== PEQUENO && <span className="tile-detalle">{t.detalle}</span>}
          </Tarjeta>
        ))}
      </div>

      <Seccion titulo="Personas activas por semana" id="uso-semanal">
        <Columnas
          columnas={p.uso.semanas.map((s) => ({
            etiqueta: fechaCorta(s.semana),
            valor: s.pequeno ? null : s.personas_activas,
            descripcion: `Semana del ${fechaCorta(s.semana)}: ${o(s.personas_activas, s.pequeno, (v) => `${numero(v)} personas activas`)}`,
          }))}
        />
        <VerDatos
          titulo="Personas activas por semana"
          columnas={["Semana", "Personas activas"]}
          filas={p.uso.semanas.map((s) => [fechaCorta(s.semana), o(s.personas_activas, s.pequeno, numero)])}
        />
      </Seccion>

      <Seccion titulo="Dominio por dimensión" id="dimensiones">
        <Barras
          max={1}
          referencia={{ valor: 0.95, nombre: "Línea punteada: dominio (P ≥ 0,95)" }}
          filas={p.dimensiones.map((d) => ({
            id: d.id,
            etiqueta: d.nombre,
            valor: d.pequeno ? null : d.p_dominio,
            texto: o(d.p_dominio, d.pequeno, prob),
          }))}
        />
        <p className="secundario">P(dominio) promedio, con el BKT. Las habilidades sin practicar cuentan con 0,30.</p>
      </Seccion>

      <Seccion titulo="Dominio por habilidad" id="habilidades" ancho>
        <Barras
          max={1}
          referencia={{ valor: 0.95, nombre: "Línea punteada: dominio (P ≥ 0,95)" }}
          filas={[...p.habilidades]
            .sort((a, b) => a.dimension.localeCompare(b.dimension) || a.nombre.localeCompare(b.nombre, "es"))
            .map((h) => ({
              id: h.id,
              grupo: NOMBRE_DIMENSION[h.dimension],
              etiqueta: h.nombre,
              valor: h.pequeno ? null : h.p_dominio,
              texto: o(h.p_dominio, h.pequeno, prob),
            }))}
        />
        <VerDatos
          titulo="Dominio por habilidad"
          columnas={["Habilidad", "Personas", "P(dominio)", "La dominan"]}
          filas={p.habilidades.map((h) => [
            h.nombre,
            o(h.personas, h.pequeno, numero),
            o(h.p_dominio, h.pequeno, prob),
            o(h.dominadas_pct, h.pequeno, pct),
          ])}
        />
      </Seccion>

      <Seccion titulo="Práctica semanal por entidad" id="entidades" ancho>
        <div className="tabla-desplazable">
          <table className="tabla-datos">
            <thead>
              <tr>
                <th scope="col">Entidad</th>
                <th scope="col" className="num">Personas</th>
                <th scope="col" className="num">Activas (7 días)</th>
                <th scope="col" className="num">Prácticas</th>
                <th scope="col" className="num">Por persona activa</th>
                <th scope="col">Habilidad más débil</th>
              </tr>
            </thead>
            <tbody>
              {p.entidades.map((e) => (
                <tr key={e.entidad}>
                  <th scope="row">{e.entidad}</th>
                  {e.pequeno ? (
                    <td colSpan={5} className="pequeno">
                      {PEQUENO}
                    </td>
                  ) : (
                    <>
                      <td className="num">{numero(e.personas ?? 0)}</td>
                      <td className="num">{numero(e.activas_semana ?? 0)}</td>
                      <td className="num">{numero(e.practicas_semana ?? 0)}</td>
                      <td className="num">{numero(e.practicas_por_persona ?? 0, 1)}</td>
                      <td>{e.habilidad_mas_debil ?? "—"}</td>
                    </>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Seccion>

      <Seccion titulo="Recordación" id="recordacion">
        <Barras
          max={100}
          filas={p.repasos.map((r) => ({
            id: String(r.dias),
            etiqueta: r.dias === 90 ? "Repaso a 3 meses" : `Repaso a ${r.dias} ${r.dias === 1 ? "día" : "días"}`,
            valor: r.pequeno ? null : r.aciertos_pct,
            texto: o(r.aciertos_pct, r.pequeno, pct),
          }))}
        />
        <p className="secundario">Aciertos en las preguntas que vuelven a salir para repasar.</p>
        <VerDatos
          titulo="Recordación"
          columnas={["Repaso", "Respuestas", "Personas", "Aciertos"]}
          filas={p.repasos.map((r) => [
            `${r.dias} días`,
            o(r.respuestas, r.pequeno, numero),
            o(r.personas, r.pequeno, numero),
            o(r.aciertos_pct, r.pequeno, pct),
          ])}
        />
      </Seccion>

      <Seccion titulo="Juegos más jugados (30 días)" id="juegos">
        {p.juegos.length === 0 ? (
          <p className="secundario">Todavía no hay partidas en grupos de 10 o más.</p>
        ) : (
          <Barras
            max={Math.max(1, ...p.juegos.map((j) => j.partidas ?? 0))}
            filas={p.juegos.map((j) => ({
              id: j.juego,
              etiqueta: (
                <>
                  {j.nombre} <span className="secundario">· {NOMBRE_TIPO[j.tipo] ?? j.tipo}</span>
                </>
              ),
              valor: j.pequeno ? null : j.partidas,
              texto: o(j.partidas, j.pequeno, numero),
            }))}
          />
        )}
      </Seccion>
    </div>
  );
}

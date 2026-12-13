// Partes del panel de confianza e impacto: conclusiones, gemelos y tablas (SPEC §8.5).
import { Pill } from "../componentes/Pill";
import { Tarjeta } from "../componentes/Tarjeta";
import {
  MEDIDAS,
  NOMBRE_CAMPO,
  NOMBRE_JUEGO,
  NOMBRE_RONDA,
  NOMBRE_VARIABLE,
  PRACTICAS_FRASE,
  RONDAS,
  coeficienteTecnico,
  conSigno,
  entero,
  fraseInvitacion,
  fraseItt,
  fraseLate,
  numero,
  parecido,
  valorMedida,
  veredicto,
} from "./formato";
import { BarrasPractica, Intervalo, TEXTO_PEQUENO } from "./graficas";
import type {
  Atricion,
  BrazoAtricion,
  ComparacionRonda,
  Distribucion,
  Estimacion,
  EstimacionLista,
  GrupoGemelo,
  GrupoIndices,
  Medida,
  Poder,
  Resultado,
} from "./tipos";

const ETIQUETA_VEREDICTO = {
  sube: { texto: "Sube", color: "verde" },
  baja: { texto: "Baja", color: "naranja" },
  incierto: { texto: "No se puede afirmar", color: "gris" },
} as const;

/** Tarjeta grande de un resultado: el efecto de recibir la invitación (ITT), la frase, el intervalo y el LATE. */
export function TarjetaEfecto({
  resultado,
  estimacion,
  simulacion,
}: {
  resultado: Resultado;
  estimacion: Estimacion | undefined;
  simulacion: boolean;
}) {
  const nombre = MEDIDAS[resultado].nombre;
  if (!estimacion || estimacion.estado === "insuficiente") {
    return (
      <Tarjeta className="efecto" aria-label={nombre}>
        <h3>{nombre}</h3>
        <p className="efecto-cifra efecto-cifra-vacia">Sin estimación</p>
        <p>Todavía no hay datos suficientes para estimar el efecto de la invitación.</p>
        {estimacion && <p className="secundario">{estimacion.motivo}</p>}
      </Tarjeta>
    );
  }
  const etiqueta = ETIQUETA_VEREDICTO[veredicto(estimacion.itt)];
  return (
    <Tarjeta className="efecto" aria-label={nombre}>
      <div className="efecto-cabeza">
        <h3>{nombre}</h3>
        <Pill color={etiqueta.color}>{etiqueta.texto}</Pill>
      </div>
      <p className="efecto-cifra">{conSigno(estimacion.itt.valor * 100)}</p>
      <p className="secundario">
        puntos de 100 por recibir la invitación
        {simulacion && estimacion.verdadero && ` · verdadero: ${conSigno(estimacion.verdadero.itt * 100)}`}
      </p>
      <p className="efecto-frase">{fraseItt(estimacion, simulacion)}</p>
      <Intervalo valor={estimacion.itt.valor * 100} bajo={estimacion.itt.ic_bajo * 100} alto={estimacion.itt.ic_alto * 100} />
      <p className="secundario">{fraseLate(estimacion, simulacion)}</p>
      <p className="secundario">
        Al entrar: {valorMedida(resultado, estimacion.promedio_base)} · Semana 8:{" "}
        {valorMedida(resultado, estimacion.promedio_ronda)} · {entero(estimacion.n)} personas
      </p>
    </Tarjeta>
  );
}

/** Poder estadístico: el efecto mínimo detectable del piloto con 200, 500 y 1.000 personas reales. */
export function TarjetaPoder({ poder }: { poder: Poder }) {
  if (poder.estado === "insuficiente") {
    return (
      <Tarjeta tono="azul" className="efecto" aria-label="Poder estadístico del piloto">
        <h3>Poder estadístico del piloto</h3>
        <p>Todavía no se puede calcular. {poder.motivo}</p>
      </Tarjeta>
    );
  }
  const principal = poder.resultados.find((r) => r.resultado === "prosocialidad") ?? poder.resultados[0];
  const [primera] = principal.filas;
  const ultima = principal.filas[principal.filas.length - 1];
  return (
    <Tarjeta tono="azul" className="efecto" aria-label="Poder estadístico del piloto">
      <h3>Poder estadístico del piloto</h3>
      <p className="efecto-frase">
        Con {entero(primera.n)} personas reales, el piloto podría detectar un efecto de la invitación de{" "}
        {numero(primera.mde_itt, 2)} desviaciones estándar o más en {MEDIDAS[principal.resultado].nombre.toLocaleLowerCase("es-CO")}{" "}
        (unos {numero(primera.mde_itt * principal.desviacion * 100)} puntos de 100). Con {entero(ultima.n)}, de{" "}
        {numero(ultima.mde_itt, 2)}.
      </p>
      <div className="tabla-envoltura">
        <table className="tabla tabla-compacta">
          <caption>Efecto mínimo detectable de la invitación (ITT), en desviaciones estándar. 80 % de poder, α = 0,05.</caption>
          <thead>
            <tr>
              <th scope="col">Resultado</th>
              {principal.filas.map((f) => (
                <th key={f.n} scope="col">
                  N = {entero(f.n)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {poder.resultados.map((r) => (
              <tr key={r.resultado}>
                <th scope="row">{MEDIDAS[r.resultado].nombre}</th>
                {r.filas.map((f) => (
                  <td key={f.n}>{numero(f.mde_itt, 2)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {primera.mde_late !== null && (
        <p className="secundario">
          Para el 2SLS (por práctica), divide entre la diferencia de práctica ({numero(principal.diferencia_practica)}{" "}
          prácticas): con {entero(primera.n)} personas, {numero(primera.mde_late * PRACTICAS_FRASE, 2)} desviaciones
          estándar por cada {PRACTICAS_FRASE} prácticas.
        </p>
      )}
      <p className="secundario">
        Fórmula: (z₀,₉₇₅ + z₀,₈) · √(1 / (p(1−p)N)) · √(1 − R²), con el R² de la base tomado de estos datos (
        {numero(principal.r2_base, 2)} en {MEDIDAS[principal.resultado].nombre.toLocaleLowerCase("es-CO")}).
      </p>
    </Tarjeta>
  );
}

/** Supuestos y límites del diseño, en lenguaje claro. */
export function SupuestosYLimites({ atricion }: { atricion: Atricion[] }) {
  const semana8 = atricion.find((a) => a.ronda === "semana8");
  const brazo = (b: BrazoAtricion | undefined) =>
    !b || b.pequeno ? "grupo pequeño" : `${numero(b.atricion * 100)} % (${entero(b.base - b.con_ronda)} de ${entero(b.base)})`;
  return (
    <ul className="notas">
      <li>
        <strong>La invitación solo debe influir porque hace practicar más (exclusión).</strong> Un pop-up podría
        influir por sí mismo, por ejemplo si suena a orden o a premio. Por eso su texto es neutro.
      </li>
      <li>
        <strong>Que una persona no contagie a otra (SUTVA).</strong> Los compañeros comparten oficina y liga: si a uno
        lo invitan, puede animar al de al lado. En el piloto real sortearemos por punto de atención, no por persona.
      </li>
      <li>
        <strong>Quién deja de jugar (atrición), por brazo.</strong> Si se van más de un lado del sorteo, la comparación
        se sesga. En la semana 8 dejó de jugar: {brazo(semana8?.z1)} con invitación y {brazo(semana8?.z0)} sin
        invitación.
      </li>
      <li>
        <strong>Jugar para quedar bien (efecto demanda).</strong> Las decisiones son anónimas, se usa el método de
        estrategia y la app dice que no afecta la evaluación de nadie.
      </li>
      <li>
        <strong>Confianza neta.</strong> Es lo que envía en el juego de confianza menos lo que regala en el dictador:
        sigue la idea de Cox (2004) de separar la confianza del altruismo.
      </li>
      <li>
        <strong>Datos sintéticos.</strong> Solo muestran que el método recupera un efecto conocido. No son evidencia de
        impacto: eso lo dirá el piloto con personas reales.
      </li>
    </ul>
  );
}

/** Tarjeta de la invitación (primera etapa): cuánto más practicó quien recibió la invitación del sorteo. */
export function TarjetaInvitacion({ estimacion, comparacion }: { estimacion: EstimacionLista | undefined; comparacion: ComparacionRonda | undefined }) {
  const z1 = comparacion && !comparacion.z1.pequeno ? comparacion.z1.valores.practica : null;
  const z0 = comparacion && !comparacion.z0.pequeno ? comparacion.z0.valores.practica : null;
  return (
    <Tarjeta tono="morado" className="efecto" aria-label="La invitación a practicar">
      <h3>La invitación a practicar</h3>
      {estimacion ? (
        <p className="efecto-frase">{fraseInvitacion(estimacion)}</p>
      ) : (
        <p className="efecto-frase">Todavía no hay datos suficientes para medir el efecto de la invitación.</p>
      )}
      {z1 !== null && z0 !== null && <BarrasPractica z1={z1} z0={z0} />}
      <p className="secundario">
        Un sorteo decide a quién le sale la invitación. Por eso la comparación no depende de las ganas de practicar de
        cada quien. La práctica cuenta juegos y preguntas completados, no solo empezados.
      </p>
    </Tarjeta>
  );
}

/** Gemelos de un tipo de grupo (entidades o canales). Nunca de una persona. */
export function ListaGemelos({ titulo, grupos }: { titulo: string; grupos: GrupoGemelo[] }) {
  return (
    <div className="gemelos">
      <h3>{titulo}</h3>
      {grupos.length === 0 ? (
        <p className="secundario">Todavía no hay grupos para comparar.</p>
      ) : (
        <ul className="gemelos-lista">
          {grupos.map((g) => (
            <li key={g.grupo}>
              <Tarjeta como="div" className="gemelo">
                <p className="gemelo-grupo">
                  <strong>{g.grupo}</strong>
                  {g.n !== null && <span className="secundario"> · {entero(g.n)} personas</span>}
                </p>
                {g.pequeno ? (
                  <p className="pequeno">{TEXTO_PEQUENO}</p>
                ) : g.gemelo === null || g.similitud === null ? (
                  <p className="secundario">No hay otro grupo de 10 personas o más con quién compararlo.</p>
                ) : (
                  <ContenidoGemelo g={g as GrupoGemelo & { gemelo: string; similitud: number }} />
                )}
              </Tarjeta>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function ContenidoGemelo({ g }: { g: GrupoGemelo & { gemelo: string; similitud: number } }) {
  const { porcentaje, texto } = parecido(g.similitud);
  const claro = g.similitud >= 0;
  return (
    <>
      <p>
        {claro ? "Su gemelo: " : "El más cercano: "}
        <strong>{g.gemelo}</strong>
      </p>
      <p className="gemelo-medidor">
        <span className="gemelo-pista" aria-hidden="true">
          <span style={{ width: `${((1 + g.similitud) / 2) * 100}%` }} />
        </span>
        <span>
          {texto} · {porcentaje}
        </span>
      </p>
      {g.parecidos.length > 0 && (
        <p className="secundario">Se parecen en {g.parecidos.map((v) => NOMBRE_VARIABLE[v]).join(" y ")}.</p>
      )}
      {g.diferencias.length > 0 && (
        <p className="secundario">
          Comparado con su gemelo, tiene{" "}
          {g.diferencias.map((d) => `${d.direccion === "mas" ? "más" : "menos"} ${NOMBRE_VARIABLE[d.variable]}`).join(" y ")}.
        </p>
      )}
    </>
  );
}

/** Los datos de las gráficas, en tabla (la vista accesible de las barras y las líneas). */
export function TablaIndices({ grupos, comparacion, medida }: { grupos: GrupoIndices[]; comparacion: ComparacionRonda[]; medida: Medida }) {
  const celda = (b: { pequeno: boolean; n: number | null; valores: Record<Medida, number | null> | null } | undefined) =>
    !b || b.pequeno || !b.valores ? "Grupo pequeño" : `${valorMedida(medida, b.valores[medida])} (${entero(b.n ?? 0)})`;
  return (
    <div className="tabla-envoltura">
      <table className="tabla">
        <caption>
          {MEDIDAS[medida].nombre} por grupo y ronda. Entre paréntesis, cuántas personas hay en el grupo.
        </caption>
        <thead>
          <tr>
            <th scope="col">Grupo</th>
            {RONDAS.map((r) => (
              <th key={r} scope="col">
                {NOMBRE_RONDA[r]}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {grupos.map((g) => (
            <tr key={g.id}>
              <th scope="row">{g.nombre}</th>
              {RONDAS.map((r) => (
                <td key={r}>{celda(g.rondas.find((b) => b.ronda === r))}</td>
              ))}
            </tr>
          ))}
          {(["z1", "z0"] as const).map((z) => (
            <tr key={z}>
              <th scope="row">{z === "z1" ? "Con invitación" : "Sin invitación"}</th>
              {RONDAS.map((r) => (
                <td key={r}>{celda(comparacion.find((c) => c.ronda === r)?.[z])}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Conteos de cada decisión (0 a 10 fichas), en tabla. */
export function TablaDistribucion({ distribucion }: { distribucion: Distribucion[] }) {
  const fichas = Array.from({ length: 11 }, (_, v) => v);
  return (
    <div className="tabla-envoltura">
      <table className="tabla tabla-compacta">
        <caption>Cuántas personas eligió cada número de fichas, por juego y ronda.</caption>
        <thead>
          <tr>
            <th scope="col">Decisión</th>
            <th scope="col">Ronda</th>
            {fichas.map((v) => (
              <th key={v} scope="col">
                {v}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {distribucion.map((d) => (
            <tr key={`${d.juego}-${d.campo}-${d.ronda}`}>
              <th scope="row">
                {NOMBRE_JUEGO[d.juego]} · {NOMBRE_CAMPO[d.campo]}
              </th>
              <td>{NOMBRE_RONDA[d.ronda]}</td>
              {d.conteos ? fichas.map((v) => <td key={v}>{entero(d.conteos?.[v] ?? 0)}</td>) : <td colSpan={11}>Grupo pequeño</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Tabla técnica: 2SLS, ITT, primera etapa, F y MCO, para quien quiera revisar el método. */
export function TablaTecnica({ estimaciones, simulacion }: { estimaciones: Estimacion[]; simulacion: boolean }) {
  return (
    <>
      <div className="tabla-envoltura">
        <table className="tabla tabla-compacta">
          <caption>ITT (principal) y 2SLS (LATE, por práctica completada) sobre cada resultado, en índices de 0 a 1.</caption>
          <thead>
            <tr>
              <th scope="col">Resultado</th>
              <th scope="col">Ronda</th>
              <th scope="col">N (Z=1 / Z=0)</th>
              <th scope="col">ITT (invitación, principal)</th>
              {simulacion && <th scope="col">ITT verdadero</th>}
              <th scope="col">2SLS (LATE)</th>
              {simulacion && <th scope="col">LATE verdadero</th>}
              <th scope="col">Primera etapa</th>
              <th scope="col">F</th>
              <th scope="col">F robusta</th>
              <th scope="col">MCO simple</th>
            </tr>
          </thead>
          <tbody>
            {estimaciones.map((e) => (
              <tr key={`${e.resultado}-${e.ronda}`}>
                <th scope="row">{MEDIDAS[e.resultado].nombre}</th>
                <td>{NOMBRE_RONDA[e.ronda]}</td>
                {e.estado === "listo" ? (
                  <>
                    <td>
                      {entero(e.n)} ({entero(e.n_z1)} / {entero(e.n_z0)})
                    </td>
                    <td>{coeficienteTecnico(e.itt)}</td>
                    {simulacion && <td>{e.verdadero ? numero(e.verdadero.itt, 4) : "—"}</td>}
                    <td>{coeficienteTecnico(e.efecto)}</td>
                    {simulacion && <td>{e.verdadero ? numero(e.verdadero.efecto, 4) : "—"}</td>}
                    <td>{coeficienteTecnico(e.primera_etapa)}</td>
                    <td>{numero(e.f_primera_etapa)}</td>
                    <td>{numero(e.f_robusta)}</td>
                    <td>{coeficienteTecnico(e.mco)}</td>
                  </>
                ) : (
                  <>
                    <td>{e.n === null ? "Grupo pequeño" : entero(e.n)}</td>
                    <td colSpan={simulacion ? 8 : 6}>Sin estimación: {e.motivo}</td>
                  </>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ul className="notas">
        <li>
          <strong>Z</strong>: la invitación a practicar (pop-up), asignada al azar. <strong>D</strong>: prácticas
          completadas (juegos y preguntas) entre la base y la ronda. <strong>Y</strong>: el índice en la ronda.
        </li>
        <li>
          ITT (el resultado principal): efecto de recibir la invitación, practique o no. 2SLS (secundario): Z como
          instrumento de D, el efecto en quienes practican más por la invitación (LATE). Controles por la base y la
          entidad, errores estándar robustos (HC1) e intervalos al 95 %. La F de la primera etapa debería pasar de 10.
        </li>
        <li>MCO simple: sesgado si quien practica más ya venía mejorando.</li>
        <li>Solo grupos de 10 personas o más. Ningún puntaje se usa para evaluar el desempeño de nadie.</li>
      </ul>
    </>
  );
}


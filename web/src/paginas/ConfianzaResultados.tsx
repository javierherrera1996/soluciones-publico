// Resultados de los juegos de confianza (HAC-32): fichas por juego, con quién se jugó y una explicación corta.
import { Link } from "react-router";
import { EstadoCargando, EstadoError, EstadoVacio } from "../componentes/EstadoSeccion";
import { Tarjeta } from "../componentes/Tarjeta";
import { useResultadosConfianza } from "../confianza/consultas";
import { ContadorAnimado } from "../confianza/piezas";
import { NOMBRE_RONDA, RONDAS, fechaLarga } from "../confianza/reglas";
import { TarjetaResultado } from "../confianza/TarjetaResultado";
import "../confianza/confianza.css";
import "./paginas.css";

export function ConfianzaResultados() {
  const consulta = useResultadosConfianza();

  const encabezado = (
    <div className="pagina-encabezado">
      <h1>Tus resultados</h1>
      <Link to="/confianza" className="enlace">
        Volver a los juegos
      </Link>
    </div>
  );

  if (consulta.isPending) {
    return (
      <div className="pagina confianza">
        {encabezado}
        <EstadoCargando />
      </div>
    );
  }
  if (consulta.isError) {
    return (
      <div className="pagina confianza">
        {encabezado}
        <EstadoError
          titulo="No pudimos traer tus resultados"
          mensaje={consulta.error.message}
          alReintentar={() => void consulta.refetch()}
          reintentando={consulta.isFetching}
        />
      </div>
    );
  }

  const { resultados, pendientes, fichas_totales, xp_bonus } = consulta.data;
  if (resultados.length === 0 && pendientes.length === 0) {
    return (
      <div className="pagina confianza">
        {encabezado}
        <EstadoVacio titulo="Todavía no has jugado">
          <p>
            Cuando juegues, aquí verás cuántas fichas ganaste y qué pasó en cada juego.{" "}
            <Link to="/confianza">Ir a los juegos</Link>
          </p>
        </EstadoVacio>
      </div>
    );
  }

  return (
    <div className="pagina confianza">
      {encabezado}

      <Tarjeta tono="naranja" className="total-fichas">
        <span className="ficha ficha-enorme" aria-hidden="true" />
        <div>
          <p className="total-fichas-numero">
            <ContadorAnimado valor={fichas_totales} /> <span>fichas</span>
          </p>
          <p>
            +{xp_bonus} XP de bonus. <span className="secundario">No cuenta en la liga.</span>
          </p>
        </div>
      </Tarjeta>

      {pendientes.length > 0 && (
        <Tarjeta tono="azul" className="pendientes">
          <h2>Esperando emparejamiento</h2>
          <p className="secundario">Te emparejamos con colegas de otra entidad. El resultado llega al día siguiente.</p>
          <ul>
            {pendientes.map((p) => (
              <li key={`${p.ronda}-${p.juego}`}>
                <strong>{p.nombre}</strong> · {NOMBRE_RONDA[p.ronda]}: listo el {fechaLarga(p.listo_desde)}
              </li>
            ))}
          </ul>
        </Tarjeta>
      )}

      {RONDAS.map((ronda) => {
        const deRonda = resultados.filter((r) => r.ronda === ronda);
        if (deRonda.length === 0) return null;
        return (
          <section key={ronda} className="resultados-ronda" aria-labelledby={`ronda-${ronda}`}>
            <h2 id={`ronda-${ronda}`}>{NOMBRE_RONDA[ronda]}</h2>
            <div className="resultados-lista">
              {deRonda.map((r) => (
                <TarjetaResultado key={`${r.ronda}-${r.juego}`} resultado={r} />
              ))}
            </div>
          </section>
        );
      })}

      <p className="secundario">
        Nadie ve tus decisiones con tu nombre. Si jugaste con jugadores sintéticos, lo dice cada resultado.
      </p>
    </div>
  );
}

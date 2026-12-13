import { Link } from "react-router";
import { Boton } from "../componentes/Boton";
import { EstadoCargando, EstadoError } from "../componentes/EstadoSeccion";
import { Pill } from "../componentes/Pill";
import { Tarjeta } from "../componentes/Tarjeta";
import { useGamificacion } from "../gamificacion/consultas";
import { useDominioDimensiones } from "../sesion/hoy/consultas";
import { DIMENSION } from "../sesion/hoy/textos";
import { useSesion } from "../sesion/sesion";
import { useSonido } from "../sonidos/sonidos";
import "./credenciales.css";

const META = 3;
const INSIGNIAS = [
  { id: "tecnica", nombre: "Atención clara", icono: "✦" },
  { id: "socioemocional", nombre: "Escucha activa", icono: "♥" },
  { id: "estrategica", nombre: "Buen criterio", icono: "◆" },
] as const;

export function Credenciales() {
  const { perfil } = useSesion();
  const dominio = useDominioDimensiones();
  const habito = useGamificacion();
  const insignias = INSIGNIAS.map((insignia) => {
    const dimension = dominio.data?.dimensiones.find((d) => d.id === insignia.id);
    const intentos = dimension?.habilidades.reduce((total, habilidad) => total + habilidad.intentos, 0) ?? 0;
    return { ...insignia, intentos };
  });
  const ganadas = insignias.filter(({ intentos }) => intentos >= META).length;
  useSonido(ganadas > 0 && "insignia");
  const record = habito.data?.racha.record;
  const fecha = new Intl.DateTimeFormat("es-CO", {
    dateStyle: "long",
    timeZone: "America/Bogota",
  }).format(new Date());

  return (
    <div className="pagina credenciales">
      <header className="pagina-encabezado">
        <div>
          <h1>Mis credenciales</h1>
          <p className="secundario">Reconocimientos por tu práctica en Cuidadores Play.</p>
        </div>
        <Link to="/progreso" className="sesion-enlace">Ver mi progreso</Link>
      </header>

      {dominio.isPending && <EstadoCargando texto="Buscando tus insignias…" />}
      {dominio.isError && (
        <EstadoError titulo="No pudimos cargar tus credenciales" mensaje="Intenta de nuevo en un momento."
          alReintentar={() => void dominio.refetch()} reintentando={dominio.isFetching} />
      )}

      {dominio.data && (
        <>
          <section className="credenciales-insignias" aria-labelledby="insignias-titulo">
            <h2 id="insignias-titulo">Mis insignias</h2>
            <ul className="credenciales-lista">
              {insignias.map(({ id, nombre, icono, intentos }) => (
                <Tarjeta key={id} como="li" className="credenciales-insignia" tono={intentos >= META ? "verde" : "neutro"}>
                  <span className="credenciales-icono" aria-hidden="true">{icono}</span>
                  <h3>{nombre}</h3>
                  <p>{DIMENSION[id].nombre}</p>
                  <Pill color={intentos >= META ? "verde" : "gris"}>
                    {intentos >= META ? "Obtenida" : `${intentos} de ${META} prácticas`}
                  </Pill>
                </Tarjeta>
              ))}
              {record !== undefined && (
                <Tarjeta como="li" className="credenciales-insignia" tono={record >= META ? "verde" : "neutro"}>
                  <span className="credenciales-icono" aria-hidden="true">✸</span>
                  <h3>Tres días seguidos</h3>
                  <p>Racha de práctica</p>
                  <Pill color={record >= META ? "verde" : "gris"}>
                    {record >= META ? "Obtenida" : `${record} de ${META} días`}
                  </Pill>
                </Tarjeta>
              )}
            </ul>
          </section>

          {ganadas === INSIGNIAS.length ? (
            <>
              <Tarjeta className="credenciales-constancia" aria-labelledby="constancia-titulo">
                <p>Cuidadores Play{perfil?.es_demo ? " · Cuenta de demostración" : ""}</p>
                <h2 id="constancia-titulo">Constancia de práctica</h2>
                <p className="credenciales-persona">{perfil?.nombre?.trim() || "Participante"}</p>
                <p>Completó al menos tres prácticas en cada dimensión de atención ciudadana: técnica, socioemocional y estratégica.</p>
                <p>Generada el {fecha}.</p>
                <small>Reconocimiento interno de Cuidadores Play, sin acreditación institucional.</small>
              </Tarjeta>
              <div className="credenciales-acciones">
                <Boton onClick={() => window.print()}>Imprimir o guardar en PDF</Boton>
              </div>
            </>
          ) : (
            <Tarjeta tono="azul" className="credenciales-pendiente">
              <h2>Constancia de práctica</h2>
              <p>Completa tres prácticas registradas por dimensión. Ya obtuviste {ganadas} de las {INSIGNIAS.length} insignias de práctica.</p>
              <Link to="/sesion" className="sesion-enlace">Seguir practicando</Link>
            </Tarjeta>
          )}
        </>
      )}
    </div>
  );
}

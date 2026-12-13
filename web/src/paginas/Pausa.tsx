import { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { Boton } from "../componentes/Boton";
import { Tarjeta } from "../componentes/Tarjeta";
import { useRegistrarPausa } from "../gamificacion/consultas";
import { esMomento, type Momento } from "../gamificacion/tipos";
import { CirculoRespiracion, FiguraEstiramiento } from "../pausa/Figuras";
import { faseRespiracion, SEGUNDOS_ESTIRAMIENTO, SEGUNDOS_RESPIRACION, segundosParaApi, TEXTO_FASE } from "../pausa/pasos";
import "../pausa/pausa.css";
import "./paginas.css";

type Paso = "inicio" | "respirar" | "estirar" | "listo";

/** Cuenta segundos mientras `activo`; empieza en -1 (un segundo para prepararse). */
function useSegundos(activo: boolean): number {
  const [t, setT] = useState(-1);
  useEffect(() => {
    if (!activo) return undefined;
    setT(-1);
    const reloj = window.setInterval(() => setT((x) => x + 1), 1000);
    return () => window.clearInterval(reloj);
  }, [activo]);
  return t;
}

/**
 * Pausa activa (tipo «pausa», no se califica): un minuto de respiración 4-4-4 y un estiramiento sencillo.
 * Al terminar deja un juego_completado con juego «pausa_activa» (POST /v1/pausa). Si llegó `?momento=`, sigue en
 * /sesion?hecho=<momento>, como los juegos.
 */
export function Pausa() {
  const [busqueda] = useSearchParams();
  const momentoParam = busqueda.get("momento");
  const momento: Momento | null = esMomento(momentoParam) ? momentoParam : null;
  const navegar = useNavigate();
  const registrar = useRegistrarPausa();
  const [paso, setPaso] = useState<Paso>("inicio");
  const inicio = useRef(0);
  const titulo = useRef<HTMLHeadingElement>(null);

  useEffect(() => titulo.current?.focus(), [paso]);

  const empezar = () => {
    inicio.current = Date.now();
    setPaso("respirar");
  };
  const terminar = () => {
    setPaso("listo");
    registrar.mutate({ segundos: segundosParaApi(Date.now() - inicio.current), momento });
  };
  const seguir = () => void navegar(momento ? `/sesion?hecho=${momento}` : "/inicio");

  return (
    <div className="pagina pausa">
      <h1 ref={titulo} tabIndex={-1}>
        Pausa activa
      </h1>
      {paso === "inicio" && (
        <Tarjeta className="pausa-tarjeta">
          <FiguraEstiramiento lado={150} />
          <h2>Un minuto para ti</h2>
          <p>
            Respira con calma y estira el cuerpo. Atender a la gente todo el día cansa: cuidarte también es parte del
            servicio.
          </p>
          <p className="pausa-fuente">
            Del curso «Cuidarme para cuidar». El Manual tiene un protocolo para la sobrecarga del propio servidor
            (capítulo III, protocolo 2.6). La pausa no se califica.
          </p>
          <div className="pausa-acciones">
            <Boton onClick={empezar}>Empezar</Boton>
          </div>
        </Tarjeta>
      )}
      {paso === "respirar" && <Respirar alTerminar={() => setPaso("estirar")} />}
      {paso === "estirar" && <Estirar alTerminar={terminar} />}
      {paso === "listo" && (
        <Tarjeta tono="verde" className="pausa-tarjeta">
          <FiguraEstiramiento lado={120} />
          <h2>¡Pausa hecha!</h2>
          {registrar.isError ? (
            <>
              <p role="alert">No pudimos guardar la pausa. {registrar.error.message}</p>
              <div className="pausa-acciones">
                <Boton onClick={() => registrar.mutate({ segundos: segundosParaApi(Date.now() - inicio.current), momento })}>
                  Intentar de nuevo
                </Boton>
                <Boton variante="secundario" onClick={seguir}>
                  Seguir sin guardar
                </Boton>
              </div>
            </>
          ) : (
            <>
              <p role="status">
                {registrar.isPending ? "Guardando tu pausa…" : "Respiraste y estiraste. Vuelve cuando lo necesites."}
              </p>
              <div className="pausa-acciones">
                <Boton onClick={seguir} disabled={registrar.isPending}>
                  {momento ? "Seguir con la sesión" : "Volver al inicio"}
                </Boton>
                {!momento && (
                  <Boton variante="secundario" onClick={() => void navegar("/liga")} disabled={registrar.isPending}>
                    Ver mi liga
                  </Boton>
                )}
              </div>
            </>
          )}
        </Tarjeta>
      )}
    </div>
  );
}

function Respirar({ alTerminar }: { alTerminar: () => void }) {
  const t = useSegundos(true);
  const fin = t >= SEGUNDOS_RESPIRACION;
  useEffect(() => {
    if (fin) alTerminar();
  }, [fin, alTerminar]);
  const { fase, cuenta } = faseRespiracion(Math.max(t, 0));
  const quedan = Math.max(SEGUNDOS_RESPIRACION - Math.max(t, 0), 0);
  return (
    <Tarjeta className="pausa-tarjeta" aria-labelledby="titulo-respirar">
      <h2 id="titulo-respirar">Respira 4-4-4</h2>
      <p className="secundario">Inhala 4 segundos, sostén 4 y exhala 4. Sigue el círculo.</p>
      <CirculoRespiracion fase={t < 0 ? "quieto" : fase} />
      <p className="pausa-fase" aria-live="polite">
        {t < 0 ? "Prepárate…" : TEXTO_FASE[fase]}
      </p>
      <p className="pausa-cuenta" aria-hidden="true">
        {t < 0 ? " " : cuenta}
      </p>
      <div
        className="pausa-progreso"
        role="progressbar"
        aria-label="Tiempo de respiración"
        aria-valuemin={0}
        aria-valuemax={SEGUNDOS_RESPIRACION}
        aria-valuenow={SEGUNDOS_RESPIRACION - quedan}
        aria-valuetext={`Quedan ${quedan} segundos`}
      >
        <span style={{ width: `${((SEGUNDOS_RESPIRACION - quedan) / SEGUNDOS_RESPIRACION) * 100}%` }} />
      </div>
      <p className="secundario">Quedan {quedan} s</p>
      <div className="pausa-acciones">
        <Boton variante="secundario" onClick={alTerminar}>
          Pasar al estiramiento
        </Boton>
      </div>
    </Tarjeta>
  );
}

function Estirar({ alTerminar }: { alTerminar: () => void }) {
  const t = useSegundos(true);
  const quedan = Math.max(SEGUNDOS_ESTIRAMIENTO - Math.max(t, 0), 0);
  return (
    <Tarjeta className="pausa-tarjeta" aria-labelledby="titulo-estirar">
      <h2 id="titulo-estirar">Brazos arriba</h2>
      <FiguraEstiramiento lado={180} animada />
      <ol className="secundario" style={{ textAlign: "left", display: "grid", gap: 6 }}>
        <li>1. Siéntate derecho, con los pies en el piso.</li>
        <li>2. Sube los brazos despacio, por encima de la cabeza, y estira hacia el techo.</li>
        <li>3. Sostén mientras respiras. Baja despacio y repite.</li>
      </ol>
      <p className="secundario">Si algo duele, para. Muévete solo hasta donde estés cómodo.</p>
      <p className="pausa-fase" aria-live="polite">
        {quedan > 0 ? `${quedan} s` : "¡Listo!"}
      </p>
      <div className="pausa-acciones">
        <Boton onClick={alTerminar}>Terminar pausa</Boton>
      </div>
    </Tarjeta>
  );
}

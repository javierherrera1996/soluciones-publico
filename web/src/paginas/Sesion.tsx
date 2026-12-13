import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { Boton } from "../componentes/Boton";
import { EstadoCargando, EstadoError } from "../componentes/EstadoSeccion";
import { Esqueleto } from "../componentes/esqueleto/Esqueleto";
import { Tarjeta } from "../componentes/Tarjeta";
import { PanelConsejos } from "../componentes/consejos/PanelConsejos";
import { nombreDePila } from "../lib/nombres";
import { avisarInicio, useSesionHoy, type OrigenPractica } from "../sesion/hoy/consultas";
import { esMomento, fechaBogota, hechosLocales, marcarHechoLocal } from "../sesion/hoy/hechosLocales";
import { TarjetaMomento, type Situacion } from "../sesion/hoy/TarjetaMomento";
import { MENSAJE_HECHO, MOMENTO, nombreJuego } from "../sesion/hoy/textos";
import type { Momento, MomentoSesion } from "../sesion/hoy/tipos";
import { useSesion } from "../sesion/sesion";
import { ColumnaConstancia, PasosSesion } from "../sesion/hoy/SiguientePaso";
import { CierreDia } from "../sesion/hoy/CierreDia";
import { reproducir, useSonido } from "../sonidos/sonidos";
import "../sesion/hoy/hoy.css";
import "./paginas.css";

/**
 * Sesión de hoy (agente T, SPEC §8.6): calentamiento, reto y bonus, en tres tarjetas grandes. Es la puerta de
 * entrada del usuario. Al volver de un juego con `?hecho=<momento>`, ese momento se marca de una vez y la sesión
 * abre el reto directamente. El resumen celebra la sesión y ofrece el bonus opcional.
 */
export function Sesion() {
  const { api, perfil } = useSesion();
  const consulta = useSesionHoy();
  const navegar = useNavigate();
  const [params, setParams] = useSearchParams();
  const usuario = perfil?.id ?? "";
  const origen: OrigenPractica = params.get("origen") === "popup_random" ? "popup_random" : "boton_normal";
  const [recien, setRecien] = useState<Momento | null>(null);
  const [empezando, setEmpezando] = useState<Momento | null>(null);
  const [locales, setLocales] = useState<Set<Momento>>(() => hechosLocales(usuario, fechaBogota()));
  const tituloActual = useRef<HTMLHeadingElement>(null);
  const arranqueAutomatico = useRef(false);

  // Lo hecho en esta visita es de cada persona: se lee cuando se sabe quién es.
  useEffect(() => {
    if (usuario) setLocales(hechosLocales(usuario, fechaBogota()));
  }, [usuario]);

  // ?hecho=<momento>: lo marca en esta visita y lo quita de la dirección (para que recargar no lo repita).
  useEffect(() => {
    const hecho = params.get("hecho");
    if (hecho === null || !usuario) return;
    if (esMomento(hecho)) {
      marcarHechoLocal(usuario, fechaBogota(), hecho);
      setLocales((anteriores) => new Set([...anteriores, hecho]));
      setRecien(hecho);
    }
    const sin = new URLSearchParams(params);
    sin.delete("hecho");
    setParams(sin, { replace: true });
  }, [params, setParams, usuario]);

  const sesion = consulta.data;
  const momentos = useMemo(() => {
    if (!sesion) return [];
    const deHoy = locales.size > 0 && sesion.fecha === fechaBogota() ? locales : new Set<Momento>();
    return sesion.momentos.map((m) => (deHoy.has(m.momento) ? { ...m, estado: "hecho" as const } : m));
  }, [sesion, locales]);

  const hecho = (m: Momento) => momentos.some((x) => x.momento === m && x.estado === "hecho");
  const completa = momentos.length > 0 && hecho("calentamiento") && hecho("reto");
  const todo = momentos.length > 0 && momentos.every((m) => m.estado === "hecho");
  const actual = momentos.find((m) => m.estado === "pendiente" && (m.momento !== "bonus" || completa))?.momento ?? null;
  const hechos = momentos.filter((m) => m.estado === "hecho").length;
  const siguiente = momentos.find((m) => m.momento === actual);
  const siguienteAutomatico = !completa && params.get("vista") !== "resumen"
    ? momentos.find((m) => m.momento === actual)
    : undefined;

  // Espera el plan actualizado y el resultado del juego antes de decidir qué abrir.
  useEffect(() => {
    if (!siguienteAutomatico || arranqueAutomatico.current || consulta.isFetching || consulta.isError || params.has("hecho")) return;

    arranqueAutomatico.current = true;
    if (!recien) void avisarInicio(api, origen);
    reproducir(recien ? "siguiente" : "empezar");
    navegar(siguienteAutomatico.ruta, { replace: true });
  }, [api, consulta.isError, consulta.isFetching, navegar, origen, params, recien, siguienteAutomatico]);

  useSonido(completa && recien !== null && "sesion_completada");

  // Tras completar el reto, deja el foco en el bonus opcional.
  useEffect(() => {
    if (recien && actual) tituloActual.current?.focus();
  }, [recien, actual]);

  async function empezar(m: MomentoSesion) {
    setEmpezando(m.momento);
    reproducir("empezar");
    if (!recien) await avisarInicio(api, origen);
    navegar(m.ruta);
  }

  function situacion(m: MomentoSesion): Situacion {
    if (m.estado === "hecho") return "hecho";
    return m.momento === actual ? "ahora" : "despues";
  }

  if (siguienteAutomatico && !consulta.isError) {
    return <div className="pagina sesion-hoy"><EstadoCargando texto="Abriendo tu práctica…" /></div>;
  }

  return (
    <div className="pagina sesion-hoy">
      <header className="pagina-encabezado">
        <div>
          <h1>Sesión de hoy</h1>
          <p className="secundario">
            Hola, {nombreDePila(perfil?.nombre, perfil?.correo)}.{" "}
            {todo ? "Ya hiciste tu práctica de hoy." : "Unos 5 minutos: calentamiento, reto y un bonus opcional."}
          </p>
        </div>
      </header>

      {consulta.isPending && <Esqueleto texto="Armando tu sesión…" forma="heroe" />}
      {consulta.isError && (
        <EstadoError
          titulo="No pudimos armar tu sesión"
          mensaje={consulta.error instanceof Error ? consulta.error.message : "Intenta de nuevo en un momento."}
          alReintentar={() => void consulta.refetch()}
          reintentando={consulta.isFetching}
        />
      )}

      {sesion && (
        <div className="hoy-columnas">
          <div className="hoy-principal">
            {!completa && siguiente && (
              <Tarjeta tono="azul" className="hoy-heroe" aria-labelledby="hoy-heroe-titulo">
                <p className="etiqueta hoy-heroe-rotulo">Tu siguiente paso</p>
                <h2 id="hoy-heroe-titulo">
                  {hechos === 0 ? "Empieza tu práctica de hoy" : `Sigue con el ${MOMENTO[siguiente.momento].nombre.toLocaleLowerCase("es-CO")}`}
                </h2>
                <p className="hoy-heroe-detalle">
                  {nombreJuego(siguiente.juego)} · {MOMENTO[siguiente.momento].duracion} · entrena {siguiente.habilidad.toLocaleLowerCase("es-CO")}
                </p>
                <PasosSesion momentos={momentos} actual={actual} />
                <Boton className="hoy-heroe-boton" onClick={() => void empezar(siguiente)} disabled={empezando !== null}>
                  {empezando
                    ? "Abriendo…"
                    : hechos === 0
                      ? "Empezar tu práctica de hoy (5 min)"
                      : `Continuar: ${MOMENTO[siguiente.momento].nombre} · ${MOMENTO[siguiente.momento].numero} de ${momentos.length}`}
                </Boton>
              </Tarjeta>
            )}

            {recien && !completa && (
              <p className="sesion-aviso" role="status">
                {MENSAJE_HECHO[recien]}
              </p>
            )}

            {todo && <CierreDia />}

            {completa && !todo && (
              <Tarjeta tono="verde" className="sesion-celebra" role="status">
                <span className="sesion-confeti" aria-hidden="true">
                  <span />
                  <span />
                  <span />
                  <span />
                  <span />
                </span>
                <h2>¡Sesión completa!</h2>
                <p>Hiciste el calentamiento y el reto. ¿Vas por el bonus? Da XP doble.</p>
                <PasosSesion momentos={momentos} actual={actual} />
                {siguiente && (
                  <Boton className="hoy-heroe-boton" onClick={() => void empezar(siguiente)} disabled={empezando !== null}>
                    {empezando ? "Abriendo…" : "Ir por el bonus (XP doble)"}
                  </Boton>
                )}
              </Tarjeta>
            )}

            {usuario && !todo && <PanelConsejos usuario={usuario} />}

            {!todo && (
            <>
            <div className="sesion-avance" role="group" aria-label="Avance de hoy">
              <p>
                Llevas <strong>{hechos}</strong> de {momentos.length}
              </p>
              <div
                className="barra"
                role="progressbar"
                aria-valuemin={0}
                aria-valuemax={momentos.length}
                aria-valuenow={hechos}
                aria-label="Momentos hechos"
              >
                <span className="barra-relleno sesion-barra" style={{ width: `${(hechos / momentos.length) * 100}%` }} />
              </div>
            </div>

            <section className="hoy-detalle" aria-labelledby="hoy-detalle-titulo">
              <h2 id="hoy-detalle-titulo" className="hoy-subtitulo">Los pasos de hoy</h2>
              <ol className="sesion-momentos" aria-label="Momentos de la sesión">
                {momentos.map((m) => (
                  <TarjetaMomento
                    key={m.momento}
                    momento={m}
                    situacion={situacion(m)}
                    empezando={empezando === m.momento}
                    alEmpezar={() => void empezar(m)}
                    tituloRef={m.momento === actual ? tituloActual : undefined}
                    compacta
                  />
                ))}
              </ol>
            </section>
            </>
            )}
          </div>

          <aside className="hoy-lateral" aria-label="Tu constancia">
            <ColumnaConstancia />
            {sesion.pausa_activa && (
              <Tarjeta tono="naranja" className="sesion-pausa">
                <div>
                  <h2>Pausa activa</h2>
                  <p className="secundario">{sesion.pausa_activa.motivo}</p>
                </div>
                <Boton variante="secundario" onClick={() => navegar(sesion.pausa_activa?.ruta ?? "/pausa")}>
                  Tomar una pausa
                </Boton>
              </Tarjeta>
            )}
            {!todo && (
              <Link to="/progreso" className="sesion-enlace">
                Ver mi progreso
              </Link>
            )}
          </aside>
        </div>
      )}
    </div>
  );
}

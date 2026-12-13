import { useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router";
import { ClienteQueryDeRespaldo } from "../admin/ClienteQueryDeRespaldo";
import { useDiferido } from "../admin/useDiferido";
import { DURACION_AVISO, ESPERA_BUSQUEDA } from "../admin/usuarios";
import { Boton } from "../componentes/Boton";
import { EstadoError, EstadoVacio } from "../componentes/EstadoSeccion";
import { Esqueleto } from "../componentes/esqueleto/Esqueleto";
import { TarjetaAprobacion } from "../componentes/aprobacion/TarjetaAprobacion";
import { MENSAJE_DEMO, mensajeError, useCambiarPregunta, useCrearPregunta, usePreguntas } from "../preguntas/consultas";
import { DetallePregunta, type Decision } from "../preguntas/DetallePregunta";
import { DialogoPregunta } from "../preguntas/DialogoPregunta";
import { FiltrosPreguntas, idPestana } from "../preguntas/FiltrosPreguntas";
import { cuantas, ESTADOS, habilidadesDisponibles, ORIGENES } from "../preguntas/formato";
import { TablaPreguntas } from "../preguntas/TablaPreguntas";
import type { CambioPregunta, EstadoPregunta, NuevaPregunta, OrigenPregunta, PreguntaAdmin } from "../preguntas/tipos";
import { useSesion } from "../sesion/sesion";
import "../admin/admin.css";
import "../preguntas/preguntas.css";

const ID_LISTA = "preguntas-lista";
const ID_NOTA_DEMO = "preguntas-nota-demo";

const LISTO: Record<Decision, string> = {
  aprobada: "¡Listo! La pregunta quedó aprobada: ya puede salir en los cursos.",
  descartada: "Listo. La pregunta quedó descartada.",
};

/** Valor de un filtro de la URL si es uno de `validos` (p. ej. /preguntas?estado=borrador&origen=ia, que enlaza
Documentos); si no, null. */
function filtroDeUrl<T extends string>(valor: string | null, validos: Record<T, unknown>): T | null {
  return valor !== null && Object.hasOwn(validos, valor) ? (valor as T) : null;
}

/** Diálogo abierto: crear (pregunta null) o editar una pregunta. */
type Dialogo = { pregunta: PreguntaAdmin | null };

/** A4 · Banco de preguntas (admin): GET, POST y PATCH /v1/admin/preguntas (SPEC §5.1, §7, §14 y §15). */
export function Preguntas() {
  return (
    <ClienteQueryDeRespaldo>
      <PaginaPreguntas />
    </ClienteQueryDeRespaldo>
  );
}

function PaginaPreguntas() {
  const { perfil } = useSesion();
  const esDemo = Boolean(perfil?.es_demo);
  const [parametros] = useSearchParams();
  const [estado, setEstado] = useState(() => filtroDeUrl<EstadoPregunta>(parametros.get("estado"), ESTADOS));
  const [origen, setOrigen] = useState(() => filtroDeUrl<OrigenPregunta>(parametros.get("origen"), ORIGENES));
  const [busqueda, setBusqueda] = useState(() => parametros.get("q") ?? "");
  const q = useDiferido(busqueda, ESPERA_BUSQUEDA);
  const lista = usePreguntas({ estado, origen, q });
  const decision = useCambiarPregunta();
  const edicion = useCambiarPregunta();
  const creacion = useCrearPregunta();

  const [abierta, setAbierta] = useState<string | null>(null);
  const [dialogo, setDialogo] = useState<Dialogo | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const disparador = useRef<HTMLButtonElement | null>(null);
  const panelLista = useRef<HTMLElement>(null);

  const habilidades = useMemo(() => habilidadesDisponibles((lista.data?.preguntas ?? []).map((p) => p.habilidad)), [lista.data]);

  useEffect(() => {
    if (!aviso) return;
    const temporizador = setTimeout(() => setAviso(null), DURACION_AVISO);
    return () => clearTimeout(temporizador);
  }, [aviso]);

  // Al cerrar el diálogo, el foco vuelve al botón que lo abrió (o a la lista, si esa pregunta ya no está).
  useEffect(() => {
    if (dialogo || !disparador.current) return;
    const boton = disparador.current;
    disparador.current = null;
    if (boton.isConnected && !boton.disabled) boton.focus();
    else panelLista.current?.focus();
  }, [dialogo]);

  function alternar(id: string) {
    if (decision.variables?.id !== id) decision.reset();
    setAbierta((actual) => (actual === id ? null : id));
  }

  function decidir(pregunta: PreguntaAdmin, nuevoEstado: Decision) {
    decision.mutate({ id: pregunta.id, cambio: { estado: nuevoEstado } }, { onSuccess: () => setAviso(LISTO[nuevoEstado]) });
  }

  function abrirDialogo(pregunta: PreguntaAdmin | null, boton: HTMLButtonElement) {
    edicion.reset();
    creacion.reset();
    disparador.current = boton;
    setDialogo({ pregunta });
  }

  function cerrarDialogo() {
    if (edicion.isPending || creacion.isPending) return;
    setDialogo(null);
  }

  function crear(nueva: NuevaPregunta) {
    creacion.mutate(nueva, {
      onSuccess: (creada) => {
        setDialogo(null);
        setAviso(
          creada.estado === "aprobada"
            ? "¡Listo! La pregunta ya está en el banco, aprobada."
            : "¡Listo! La pregunta quedó como borrador para revisarla después.",
        );
      },
    });
  }

  function editar(pregunta: PreguntaAdmin, cambio: CambioPregunta) {
    edicion.mutate(
      { id: pregunta.id, cambio },
      {
        onSuccess: (editada) => {
          setDialogo(null);
          setAviso(
            editada.cita_verificada
              ? "¡Listo! Guardamos los cambios."
              : "Guardamos los cambios, pero la pregunta quedó sin cita: corrige la cita para poder aprobarla.",
          );
        },
      },
    );
  }

  const hayFiltros = Boolean(estado || origen);
  const textoBuscado = q.trim();
  let contenido;
  if (lista.isPending) {
    contenido = <Esqueleto texto="Cargando el banco…" forma="tabla" cuantos={5} />;
  } else if (lista.isError) {
    contenido = (
      <EstadoError
        titulo="No pudimos cargar el banco"
        mensaje={lista.error.message}
        alReintentar={() => void lista.refetch()}
        reintentando={lista.isFetching}
      />
    );
  } else if (lista.data.preguntas.length === 0) {
    if (textoBuscado) {
      contenido = (
        <EstadoVacio titulo="Ninguna pregunta coincide con la búsqueda">
          <p className="secundario">Prueba con otra palabra, un curso o una habilidad.</p>
          <button type="button" className="enlace" onClick={() => setBusqueda("")}>
            Borrar la búsqueda
          </button>
        </EstadoVacio>
      );
    } else if (hayFiltros) {
      contenido = (
        <EstadoVacio titulo="No hay preguntas con estos filtros">
          <button
            type="button"
            className="enlace"
            onClick={() => {
              setEstado(null);
              setOrigen(null);
            }}
          >
            Ver todas las preguntas
          </button>
        </EstadoVacio>
      );
    } else {
      contenido = (
        <EstadoVacio titulo="El banco todavía está vacío">
          <p className="secundario">Crea la primera pregunta o carga las semillas de los cursos de ejemplo.</p>
        </EstadoVacio>
      );
    }
  } else {
    contenido = (
      <TablaPreguntas
        preguntas={lista.data.preguntas}
        abierta={abierta}
        alAlternar={alternar}
        detalle={(pregunta) => {
          const esta = decision.variables?.id === pregunta.id;
          return (
            <DetallePregunta
              pregunta={pregunta}
              esDemo={esDemo}
              idNotaDemo={ID_NOTA_DEMO}
              guardando={esta && decision.isPending ? ((decision.variables?.cambio.estado as Decision | undefined) ?? null) : null}
              ocupado={decision.isPending}
              error={esta && decision.isError ? mensajeError(decision.error, esDemo) : null}
              alDecidir={(nuevoEstado) => decidir(pregunta, nuevoEstado)}
              alEditar={(boton) => abrirDialogo(pregunta, boton)}
            />
          );
        }}
      />
    );
  }

  let resumen = "";
  if (lista.isFetching) resumen = "Buscando…";
  else if (lista.data) resumen = `${cuantas(lista.data.preguntas.length)} en la lista.`;

  const enEdicion = dialogo?.pregunta ?? null;
  // Las que propuso la IA y esperan una persona: una tarjeta clara por pregunta, con los mismos manejadores.
  const pendientesIA = (lista.data?.preguntas ?? []).filter((p) => p.estado === "borrador" && p.origen === "ia");
  return (
    <div className="preguntas">
      <header className="preguntas-encabezado">
        <div className="preguntas-encabezado-texto">
          <h1>Banco de preguntas</h1>
          <p className="secundario">
            Las preguntas de los cursos. Solo las aprobadas llegan a los usuarios; las que propone la IA esperan como borrador
            hasta que una persona las revise.
          </p>
        </div>
        <Boton
          className="preguntas-nueva"
          icono="+"
          onClick={(evento) => abrirDialogo(null, evento.currentTarget)}
          disabled={esDemo}
          aria-haspopup="dialog"
          aria-describedby={esDemo ? ID_NOTA_DEMO : undefined}
        >
          Nueva pregunta
        </Boton>
      </header>

      {esDemo && (
        <p id={ID_NOTA_DEMO} className="preguntas-nota-demo">
          {MENSAJE_DEMO}
        </p>
      )}

      {pendientesIA.length > 0 && (
        <section className="aprobacion-zona" aria-labelledby="aprobacion-titulo">
          <h2 id="aprobacion-titulo" className="aprobacion-zona-titulo">
            Esperan tu aprobación · {pendientesIA.length}
          </h2>
          <div className="aprobacion-rejilla">
            {pendientesIA.map((pregunta) => {
              const esta = decision.variables?.id === pregunta.id;
              return (
                <TarjetaAprobacion
                  key={pregunta.id}
                  pregunta={pregunta}
                  guardando={esta && decision.isPending ? ((decision.variables?.cambio.estado as Decision | undefined) ?? null) : null}
                  ocupado={decision.isPending}
                  bloqueada={esDemo}
                  error={esta && decision.isError ? mensajeError(decision.error, esDemo) : null}
                  alAprobar={() => decidir(pregunta, "aprobada")}
                  alRechazar={() => decidir(pregunta, "descartada")}
                  alEditar={(boton) => abrirDialogo(pregunta, boton)}
                />
              );
            })}
          </div>
        </section>
      )}

      <FiltrosPreguntas
        estado={estado}
        alCambiarEstado={setEstado}
        origen={origen}
        alCambiarOrigen={setOrigen}
        conteo={lista.data?.conteo}
        busqueda={busqueda}
        alBuscar={setBusqueda}
        idLista={ID_LISTA}
      />

      <p className="solo-lector" role="status" aria-live="polite">
        {resumen}
      </p>

      <section
        ref={panelLista}
        id={ID_LISTA}
        role="tabpanel"
        aria-labelledby={idPestana(estado)}
        aria-busy={lista.isFetching}
        tabIndex={-1}
        className="preguntas-panel"
      >
        {contenido}
      </section>

      <p className="preguntas-nota">
        Una pregunta sin fuente no entra al banco. Si su cita viene de un documento y no aparece tal cual, queda «sin cita» y
        no se puede aprobar hasta corregirla.
      </p>

      <div className="preguntas-aviso-zona" role="status" aria-live="polite">
        {aviso && (
          <div className="preguntas-aviso">
            <span>{aviso}</span>
            <button type="button" className="enlace" aria-label="Cerrar aviso" onClick={() => setAviso(null)}>
              Cerrar
            </button>
          </div>
        )}
      </div>

      {dialogo && (
        <DialogoPregunta
          key={enEdicion?.id ?? "nueva"}
          pregunta={enEdicion}
          habilidades={habilidades}
          guardando={enEdicion ? edicion.isPending : creacion.isPending}
          error={enEdicion ? edicion.error : creacion.error}
          esDemo={esDemo}
          alCrear={crear}
          alEditar={(cambio) => enEdicion && editar(enEdicion, cambio)}
          alCerrar={cerrarDialogo}
        />
      )}
    </div>
  );
}

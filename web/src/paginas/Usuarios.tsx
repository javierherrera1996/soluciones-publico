import { useEffect, useRef, useState } from "react";
import { ClienteQueryDeRespaldo } from "../admin/ClienteQueryDeRespaldo";
import { DialogoCambioRol, rolContrario } from "../admin/DialogoCambioRol";
import { FiltrosUsuarios, idPestana } from "../admin/FiltrosUsuarios";
import { plural } from "../admin/formato";
import { TablaUsuarios } from "../admin/TablaUsuarios";
import type { UsuarioAdmin } from "../admin/tipos";
import { useDiferido } from "../admin/useDiferido";
import { DURACION_AVISO, ESPERA_BUSQUEDA, useCambiarRol, useUsuarios } from "../admin/usuarios";
import { EstadoError, EstadoVacio } from "../componentes/EstadoSeccion";
import { Esqueleto } from "../componentes/esqueleto/Esqueleto";
import type { Rol } from "../lib/tipos";
import { useSesion } from "../sesion/sesion";
import "../admin/admin.css";

const ID_LISTA = "usuarios-lista";

/** A2 · Usuarios y roles (admin): GET y PATCH /v1/admin/usuarios (SPEC §5.1, §14 y §15). */
export function Usuarios() {
  return (
    <ClienteQueryDeRespaldo>
      <PaginaUsuarios />
    </ClienteQueryDeRespaldo>
  );
}

function PaginaUsuarios() {
  const { perfil } = useSesion();
  const [rol, setRol] = useState<Rol | null>(null);
  const [busqueda, setBusqueda] = useState("");
  const q = useDiferido(busqueda, ESPERA_BUSQUEDA);
  const lista = useUsuarios({ rol, q });
  const cambio = useCambiarRol();

  const [elegido, setElegido] = useState<UsuarioAdmin | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const disparador = useRef<HTMLButtonElement | null>(null);
  const panelLista = useRef<HTMLElement>(null);

  useEffect(() => {
    if (!aviso) return;
    const temporizador = setTimeout(() => setAviso(null), DURACION_AVISO);
    return () => clearTimeout(temporizador);
  }, [aviso]);

  // Al cerrar el diálogo, el foco vuelve al botón que lo abrió (o a la lista, si esa fila ya no está).
  useEffect(() => {
    if (elegido || !disparador.current) return;
    const boton = disparador.current;
    disparador.current = null;
    if (boton.isConnected) boton.focus();
    else panelLista.current?.focus();
  }, [elegido]);

  function abrirDialogo(usuario: UsuarioAdmin, boton: HTMLButtonElement) {
    cambio.reset();
    disparador.current = boton;
    setElegido(usuario);
  }

  function cerrarDialogo() {
    if (cambio.isPending) return;
    cambio.reset();
    setElegido(null);
  }

  function confirmarCambio() {
    if (!elegido) return;
    const destino = rolContrario(elegido.perfil.rol);
    const nombre = elegido.perfil.nombre ?? elegido.perfil.correo;
    cambio.mutate(
      { id: elegido.perfil.id, rol: destino },
      {
        onSuccess: () => {
          setElegido(null);
          setAviso(`¡Listo! ${nombre} ahora es ${destino}.`);
        },
      },
    );
  }

  const textoBuscado = q.trim();
  let contenido;
  if (lista.isPending) {
    contenido = <Esqueleto texto="Cargando personas…" forma="tabla" cuantos={5} />;
  } else if (lista.isError) {
    contenido = (
      <EstadoError
        titulo="No pudimos cargar la lista"
        mensaje={lista.error.message}
        alReintentar={() => void lista.refetch()}
        reintentando={lista.isFetching}
      />
    );
  } else if (lista.data.usuarios.length === 0) {
    contenido = textoBuscado ? (
      <EstadoVacio titulo="Nadie coincide con la búsqueda">
        <p className="secundario">Prueba con otro nombre o correo.</p>
        <button type="button" className="enlace" onClick={() => setBusqueda("")}>
          Borrar la búsqueda
        </button>
      </EstadoVacio>
    ) : (
      <EstadoVacio titulo={rol ? `Todavía no hay ${rol === "admin" ? "admins" : "usuarios"}` : "Todavía no hay personas"}>
        <p className="secundario">Cuando alguien entre por primera vez, aparecerá aquí.</p>
      </EstadoVacio>
    );
  } else {
    contenido = <TablaUsuarios usuarios={lista.data.usuarios} idActual={perfil?.id} alCambiarRol={abrirDialogo} />;
  }

  let resumen = "";
  if (lista.isFetching) resumen = "Buscando…";
  else if (lista.data) resumen = `${plural(lista.data.usuarios.length, "persona", "personas")} en la lista.`;

  return (
    <div className="usuarios">
      <header className="usuarios-encabezado">
        <h1>Usuarios</h1>
        <p className="secundario">Los usuarios practican cada día. Los admin ven el panel y gestionan personas y casos.</p>
      </header>

      <FiltrosUsuarios
        rol={rol}
        alCambiarRol={setRol}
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
        aria-labelledby={idPestana(rol)}
        aria-busy={lista.isFetching}
        tabIndex={-1}
        className="usuarios-panel"
      >
        {contenido}
      </section>

      <p className="usuarios-nota">Quien entra por primera vez queda como usuario. Solo un admin puede cambiar el rol.</p>

      <div className="usuarios-aviso-zona" role="status" aria-live="polite">
        {aviso && (
          <div className="usuarios-aviso">
            <span>{aviso}</span>
            <button type="button" className="enlace" aria-label="Cerrar aviso" onClick={() => setAviso(null)}>
              Cerrar
            </button>
          </div>
        )}
      </div>

      {elegido && (
        <DialogoCambioRol
          usuario={elegido}
          guardando={cambio.isPending}
          error={cambio.error}
          esDemo={Boolean(perfil?.es_demo)}
          alConfirmar={confirmarCambio}
          alCerrar={cerrarDialogo}
        />
      )}
    </div>
  );
}

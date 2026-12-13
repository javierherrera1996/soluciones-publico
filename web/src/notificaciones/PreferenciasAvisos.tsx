import { useEffect, useId, useState } from "react";
import { Boton } from "../componentes/Boton";
import { EstadoCargando, EstadoError } from "../componentes/EstadoSeccion";
import { LimiteError } from "../componentes/LimiteError";
import { Tarjeta } from "../componentes/Tarjeta";
import { config } from "../config";
import { ErrorApi, MENSAJE_INESPERADO } from "../lib/api";
import { useSesion } from "../sesion/sesion";
import { esNoDisponible, useClienteAvisos } from "./cliente";
import { useGuardarPreferencias, useLlavePush, usePreferencias } from "./consultas";
import { etiquetaHora, HORAS } from "./formato";
import { aSuscripcion, ErrorPush, MENSAJES_PUSH, pedirPermiso, soportaPush, suscribirEsteNavegador, suscripcionActual } from "./push";
import type { PreferenciasNotificacion } from "./tipos";
import "./notificaciones.css";

export const MENSAJE_PUSH_NO_DISPONIBLE =
  "Los avisos push todavía no están disponibles. Igual verás tus avisos en la campana.";
export const MENSAJE_PUSH_MOCKS = "En el modo de prueba los avisos push no llegan al dispositivo, pero tu elección se guarda.";

type Mensaje = { tono: "ok" | "error"; texto: string } | null;
/** Si este navegador ya recibe los push (tiene permiso y suscripción). */
type Dispositivo = "suscrito" | "sin_suscribir" | "desconocido";

function mensajeDe(error: unknown): string {
  if (error instanceof ErrorPush) return error.message;
  if (esNoDisponible(error)) return MENSAJE_PUSH_NO_DISPONIBLE;
  if (error instanceof ErrorApi) return error.message;
  return MENSAJE_INESPERADO;
}

/** Sección «Avisos» de 07 · Perfil: recordatorio diario, su hora y los push en este dispositivo. */
export function PreferenciasAvisos() {
  return (
    <LimiteError titulo="No pudimos mostrar tus avisos">
      <SeccionAvisos />
    </LimiteError>
  );
}

function SeccionAvisos() {
  const preferencias = usePreferencias();
  const id = useId();

  if (preferencias.isPending) {
    return (
      <Tarjeta aria-labelledby={`${id}-titulo`}>
        <h2 id={`${id}-titulo`}>Avisos</h2>
        <EstadoCargando texto="Cargando tus avisos…" />
      </Tarjeta>
    );
  }
  if (preferencias.isError) {
    return (
      <EstadoError
        titulo="No pudimos cargar tus avisos"
        mensaje={mensajeDe(preferencias.error)}
        alReintentar={() => void preferencias.refetch()}
        reintentando={preferencias.isFetching}
      />
    );
  }
  return <FormularioAvisos id={id} preferencias={preferencias.data} />;
}

function FormularioAvisos({ id, preferencias: p }: { id: string; preferencias: PreferenciasNotificacion }) {
  const { api } = useSesion();
  const cliente = useClienteAvisos();
  const guardar = useGuardarPreferencias();
  // Push de verdad en este navegador: con soporte y sin mocks (con mocks no está public/sw.js, sino el de MSW).
  const pushReal = !config.usarMocks && soportaPush();
  const llave = useLlavePush(pushReal);
  const [trabajando, setTrabajando] = useState(false);
  const [mensaje, setMensaje] = useState<Mensaje>(null);
  const [dispositivo, setDispositivo] = useState<Dispositivo>("desconocido");

  useEffect(() => {
    if (!pushReal) return;
    let vigente = true;
    suscripcionActual().then(
      (s) => vigente && setDispositivo(s && Notification.permission === "granted" ? "suscrito" : "sin_suscribir"),
      () => vigente && setDispositivo("desconocido"),
    );
    return () => {
      vigente = false;
    };
  }, [pushReal]);

  const ocupado = trabajando || guardar.isPending;
  const pushNoDisponible = pushReal && llave.isError && esNoDisponible(llave.error);
  const sinSoporte = !config.usarMocks && !soportaPush();
  // Apagar siempre se puede; prender, solo si este navegador puede recibirlos (o en modo de prueba).
  const puedePrender = config.usarMocks || (pushReal && !pushNoDisponible && !llave.isPending);

  async function guardarCon(cambio: Partial<PreferenciasNotificacion>, exito: string) {
    setMensaje(null);
    try {
      await guardar.mutateAsync({ ...p, ...cambio });
      setMensaje({ tono: "ok", texto: exito });
    } catch (error) {
      setMensaje({ tono: "error", texto: mensajeDe(error) });
    }
  }

  /** Permiso, llave, suscripción del navegador y POST /v1/notificaciones/suscripcion. */
  async function suscribirAqui() {
    await pedirPermiso(); // primero: algunos navegadores solo lo piden como respuesta directa al toque
    const clave = llave.data ?? (await llave.refetch({ throwOnError: true })).data;
    if (!clave) throw new ErrorPush("fallo", MENSAJES_PUSH.fallo);
    await api.post("/v1/notificaciones/suscripcion", await suscribirEsteNavegador(clave));
    setDispositivo("suscrito");
  }

  async function conTrabajo(tarea: () => Promise<void>) {
    setTrabajando(true);
    setMensaje(null);
    try {
      await tarea();
    } catch (error) {
      setMensaje({ tono: "error", texto: mensajeDe(error) });
    } finally {
      setTrabajando(false);
    }
  }

  const prenderPush = () =>
    conTrabajo(async () => {
      if (pushReal) await suscribirAqui();
      await guardar.mutateAsync({ ...p, push_activo: true });
      setMensaje({ tono: "ok", texto: config.usarMocks ? MENSAJE_PUSH_MOCKS : "¡Listo! Te avisaremos también en este dispositivo." });
    });

  const apagarPush = () =>
    conTrabajo(async () => {
      const suscripcion = pushReal ? await suscripcionActual() : null;
      if (suscripcion) {
        try {
          await cliente.delete("/v1/notificaciones/suscripcion", aSuscripcion(suscripcion));
        } finally {
          await suscripcion.unsubscribe().catch(() => false);
          setDispositivo("sin_suscribir");
        }
      }
      await guardar.mutateAsync({ ...p, push_activo: false });
      setMensaje({ tono: "ok", texto: "Listo. Ya no te enviaremos avisos push." });
    });

  const recibirAqui = () =>
    conTrabajo(async () => {
      await suscribirAqui();
      setMensaje({ tono: "ok", texto: "¡Listo! Este dispositivo también recibirá tus avisos." });
    });

  let notaPush: string | null = null;
  if (config.usarMocks) notaPush = MENSAJE_PUSH_MOCKS;
  else if (sinSoporte) notaPush = MENSAJES_PUSH.sin_soporte;
  else if (pushNoDisponible) notaPush = MENSAJE_PUSH_NO_DISPONIBLE;
  const faltaEsteDispositivo = pushReal && p.push_activo && dispositivo === "sin_suscribir" && !pushNoDisponible;

  return (
    <Tarjeta className="avisos-preferencias" aria-labelledby={`${id}-titulo`} aria-busy={ocupado}>
      <h2 id={`${id}-titulo`}>Avisos</h2>
      <p className="secundario">
        Te recordamos practicar a la hora que elijas. Si tienes racha y no has practicado, te avisamos desde las 6:00 p. m.
      </p>

      <label className="avisos-interruptor">
        <input
          type="checkbox"
          role="switch"
          checked={p.recordatorio_activo}
          disabled={ocupado}
          onChange={(e) =>
            void guardarCon(
              { recordatorio_activo: e.target.checked },
              e.target.checked ? "Listo. Te recordaremos practicar cada día." : "Listo. Ya no te enviaremos el recordatorio diario.",
            )
          }
        />
        <span>
          <strong>Recordatorio diario</strong>
          <span className="secundario">Un aviso para tu práctica de cada día.</span>
        </span>
      </label>

      <label className="avisos-hora">
        <span>Hora del recordatorio (hora de Colombia)</span>
        <select
          value={p.hora_recordatorio === null ? "" : String(p.hora_recordatorio)}
          disabled={ocupado || !p.recordatorio_activo}
          onChange={(e) => {
            const hora = e.target.value === "" ? null : Number(e.target.value);
            void guardarCon(
              { hora_recordatorio: hora },
              hora === null ? "Listo. Quitamos la hora del recordatorio." : `Listo. Te recordaremos a las ${etiquetaHora(hora)}`,
            );
          }}
        >
          <option value="">Sin hora</option>
          {HORAS.map((hora) => (
            <option key={hora} value={hora}>
              {etiquetaHora(hora)}
            </option>
          ))}
        </select>
      </label>
      {p.recordatorio_activo && p.hora_recordatorio === null && (
        <p className="secundario">Elige una hora para recibir el recordatorio.</p>
      )}

      <label className="avisos-interruptor">
        <input
          type="checkbox"
          role="switch"
          checked={p.push_activo}
          disabled={ocupado || (!p.push_activo && !puedePrender)}
          onChange={(e) => void (e.target.checked ? prenderPush() : apagarPush())}
        />
        <span>
          <strong>Avisos en este dispositivo</strong>
          <span className="secundario">Notificaciones del navegador, aunque no tengas la app abierta.</span>
        </span>
      </label>
      {notaPush && <p className="secundario">{notaPush}</p>}
      {faltaEsteDispositivo && (
        <div className="avisos-dispositivo">
          <p className="secundario">Este dispositivo todavía no recibe tus avisos.</p>
          <Boton variante="secundario" onClick={() => void recibirAqui()} disabled={ocupado}>
            Recibirlos aquí
          </Boton>
        </div>
      )}

      {mensaje && (
        <p className={mensaje.tono === "error" ? "avisos-error" : "avisos-ok"} role={mensaje.tono === "error" ? "alert" : "status"}>
          {mensaje.texto}
        </p>
      )}
    </Tarjeta>
  );
}

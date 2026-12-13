// Tipos de las notificaciones, escritos a mano e iguales a contratos/schemas/. Si un schema cambia, cambia aquí
// en el mismo PR.

/** notificacion.schema.json → tipo */
export type TipoNotificacion =
  | "recordatorio"
  | "racha_en_riesgo"
  | "repaso"
  | "preguntas_nuevas"
  | "rol_cambiado"
  | "sistema";

/** notificacion.schema.json: un aviso para quien entra (los dos roles). */
export type Notificacion = {
  id: string;
  tipo: TipoNotificacion;
  titulo: string;
  cuerpo: string;
  /** Ruta interna de la app, p. ej. «/inicio». Nunca un enlace externo. */
  url: string | null;
  /** Fecha y hora ISO 8601. */
  creada: string;
  leida: boolean;
};

/** lista_notificaciones.schema.json: GET /v1/notificaciones, las más recientes primero. */
export type ListaNotificaciones = {
  notificaciones: Notificacion[];
  /** Cuántas hay sin leer en total, para el globo de la campana. */
  sin_leer: number;
};

/** preferencias_notificacion.schema.json: GET y PUT /v1/notificaciones/preferencias. */
export type PreferenciasNotificacion = {
  recordatorio_activo: boolean;
  /** Hora de Bogotá, de 0 a 23; null si no eligió. */
  hora_recordatorio: number | null;
  push_activo: boolean;
};

/** suscripcion_push.schema.json: lo que devuelve PushSubscription.toJSON(), tal cual. */
export type SuscripcionPush = {
  endpoint: string;
  expirationTime?: number | null;
  keys: { p256dh: string; auth: string };
};

/** clave_push.schema.json: GET /v1/notificaciones/clave. */
export type ClavePush = { clave_publica: string };

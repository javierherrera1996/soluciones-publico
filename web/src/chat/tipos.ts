// Tipos del chat de escenarios (contratos/schemas/chat_entrada y chat_respuesta).
export type RolChat = "usuario" | "asistente";

export type MensajeChat = { rol: RolChat; texto: string };

export type CitaChat = { entrada: string; capitulo: string; pagina: number; texto: string };

export type RespuestaChat = { texto: string; citas: CitaChat[] };

/** Un mensaje en pantalla: las respuestas de la IA traen sus citas del Manual. */
export type MensajeEnPantalla = MensajeChat & { citas?: CitaChat[] };

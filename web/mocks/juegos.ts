// Juegos rápidos falsos (SPEC §16): GET /v1/juegos/{juego}/siguiente con los ejemplos de contratos/ejemplos/, POST
// .../respuesta calificado con las mismas reglas de api/app/juegos/calificar.py, POST .../pregunta_manual/leccion y la
// Pregunta del Manual (GET /v1/preguntas/siguiente y POST /v1/preguntas/{id}/respuesta) con cinco preguntas reales de
// contenido/preguntas/ que cubren los cuatro estilos de la pantalla.
import { http, HttpResponse } from "msw";
import noAutenticado from "../../contratos/ejemplos/error.no_autenticado.json";
import sinPermiso from "../../contratos/ejemplos/error.sin_permiso.json";
import laFila from "../../contratos/ejemplos/juego_la_fila.json";
import laFilaContenido from "../../contratos/ejemplos/juego_la_fila_contenido.json";
import leccionResultado from "../../contratos/ejemplos/juego_leccion_resultado.json";
import queLeFalto from "../../contratos/ejemplos/juego_que_le_falto.json";
import queLeFaltoContenido from "../../contratos/ejemplos/juego_que_le_falto_contenido.json";
import termometro from "../../contratos/ejemplos/juego_termometro.json";
import termometroContenido from "../../contratos/ejemplos/juego_termometro_contenido.json";
import preguntaEjemplo from "../../contratos/ejemplos/pregunta.json";
import resultadoEjemplo from "../../contratos/ejemplos/resultado_pregunta.json";
import type { AvanceHabilidad, Fuente, Momento, Pregunta, ResultadoPregunta } from "../src/juegos/tipos";
import type { CuerpoError, Rol } from "../src/lib/tipos";
import { rolDeTokenSimulado } from "../src/sesion/fuentes";

function negar(request: Request, roles: Rol[]): Response | undefined {
  const cabecera = request.headers.get("Authorization") ?? "";
  const rol = rolDeTokenSimulado(cabecera.replace(/^Bearer\s+/i, ""));
  if (!rol) return HttpResponse.json(noAutenticado, { status: 401 });
  if (!roles.includes(rol)) return HttpResponse.json(sinPermiso, { status: 403 });
  return undefined;
}

function error(codigo: CuerpoError["error"]["codigo"], mensaje: string, estado: number): Response {
  const cuerpo: CuerpoError = { error: { codigo, mensaje, reintentable: false } };
  return HttpResponse.json(cuerpo, { status: estado });
}

const SIN_CASOS = "Por hoy ya jugaste todos los casos de este juego. Vuelve mañana.";

// Calificación (igual a api/app/juegos/calificar.py) ---------------------------------------------------

/** Lo que la persona respondió no encaja con el ítem: la ruta responde VALIDACION. */
export class RespuestaInvalida extends Error {}

type PorHabilidad = Map<string, boolean[]>;

function sumar(por: PorHabilidad, habilidad: string, acierto: boolean) {
  por.set(habilidad, [...(por.get(habilidad) ?? []), acierto]);
}

function avance(por: PorHabilidad): AvanceHabilidad[] {
  return [...por].map(([id, v]) => ({ id, aciertos: v.filter(Boolean).length, total: v.length }));
}

type Calificacion = { detalle: Record<string, unknown>; por: PorHabilidad };

type ContenidoQueLeFalto = {
  opciones: Array<{ id: string; texto: string; falta: boolean; habilidad: string }>;
  explicacion: string;
  respuesta_mejorada: string;
  fuentes: Fuente[];
};

export function calificarQueLeFalto(item: ContenidoQueLeFalto, marcadas: string[]): Calificacion {
  const ids = item.opciones.map((o) => o.id);
  const sobran = marcadas.filter((m) => !ids.includes(m));
  if (sobran.length) throw new RespuestaInvalida(`Esas opciones no están en el caso: ${sobran.join(", ")}.`);
  const por: PorHabilidad = new Map();
  const opciones = item.opciones.map((o) => {
    const marcada = marcadas.includes(o.id);
    const acierto = marcada === o.falta;
    sumar(por, o.habilidad, acierto);
    return { id: o.id, texto: o.texto, falta: o.falta, marcada, acierto, habilidad: o.habilidad };
  });
  return {
    detalle: {
      perfecto: opciones.every((o) => o.acierto),
      opciones,
      explicacion: item.explicacion,
      respuesta_mejorada: item.respuesta_mejorada,
      fuentes: item.fuentes,
    },
    por,
  };
}

type OpcionContenidoTermometro = { id: string; texto: string; efecto: number; va_a: string; retro: string; fuente: Fuente };
type ContenidoTermometro = {
  habilidades: string[];
  animo_inicial: number;
  meta: number;
  inicio: string;
  nodos: Array<{ id: string; ciudadano: string; fin: boolean; habilidad?: string | null; opciones: OpcionContenidoTermometro[] }>;
};

const acotar = (animo: number) => Math.max(0, Math.min(100, animo));

export function calificarTermometro(item: ContenidoTermometro, elegidas: string[]): Calificacion {
  const nodos = new Map(item.nodos.map((n) => [n.id, n]));
  let actual = nodos.get(item.inicio)!;
  let animo = acotar(item.animo_inicial);
  const por: PorHabilidad = new Map();
  const recorrido = elegidas.map((opcionId, i) => {
    if (actual.fin) throw new RespuestaInvalida("La conversación ya había terminado: sobran decisiones.");
    const elegida = actual.opciones.find((o) => o.id === opcionId);
    if (!elegida) throw new RespuestaInvalida(`En el turno ${i + 1} no existe la opción «${opcionId}».`);
    // Como max() de Python: con empate gana la primera.
    const mejor = actual.opciones.reduce((m, o) => (o.efecto > m.efecto ? o : m));
    const acierto = elegida.efecto === mejor.efecto && elegida.efecto > 0;
    animo = acotar(animo + elegida.efecto);
    const habilidad = actual.habilidad || item.habilidades[0]!;
    sumar(por, habilidad, acierto);
    const paso = {
      nodo: actual.id,
      ciudadano: actual.ciudadano,
      elegida: { id: elegida.id, texto: elegida.texto, efecto: elegida.efecto },
      animo,
      acierto,
      habilidad,
      retro: elegida.retro,
      fuente: elegida.fuente,
      mejor: acierto ? null : { texto: mejor.texto, retro: mejor.retro },
    };
    const siguiente = nodos.get(elegida.va_a);
    if (!siguiente) throw new RespuestaInvalida("El caso tiene un camino roto.");
    actual = siguiente;
    return paso;
  });
  if (!actual.fin) throw new RespuestaInvalida("Faltan decisiones: la conversación no llegó a un final.");
  return {
    detalle: {
      animo_inicial: acotar(item.animo_inicial),
      animo_final: animo,
      meta: item.meta,
      gano: animo >= item.meta,
      final: actual.ciudadano,
      recorrido,
    },
    por,
  };
}

type PersonaContenidoFila = {
  id: string;
  emoji: string;
  descripcion: string;
  dice: string | null;
  llegada: number;
  prioritaria: boolean;
  motivo: string;
  fuente: Fuente;
  habilidad: string;
};
type ContenidoLaFila = { personas: PersonaContenidoFila[]; regla: string; fuentes: Fuente[] };

/** Prioritarias por orden de llegada y después el turno regular por orden de llegada. */
export function ordenCorrecto(item: ContenidoLaFila): string[] {
  const personas = [...item.personas].sort((a, b) => a.llegada - b.llegada);
  return [...personas.filter((p) => p.prioritaria), ...personas.filter((p) => !p.prioritaria)].map((p) => p.id);
}

export function calificarLaFila(item: ContenidoLaFila, orden: string[]): Calificacion {
  const porId = new Map(item.personas.map((p) => [p.id, p]));
  const completos = [...orden].sort().join("|") === [...porId.keys()].sort().join("|");
  if (!completos || new Set(orden).size !== orden.length) {
    throw new RespuestaInvalida("Ordena a todas las personas de la fila, cada una una sola vez.");
  }
  const correcto = ordenCorrecto(item);
  const k = item.personas.filter((p) => p.prioritaria).length;
  const por: PorHabilidad = new Map();
  const personas = orden.map((id, i) => {
    const p = porId.get(id)!;
    const posicion = i + 1;
    const acierto = p.prioritaria ? posicion <= k : correcto.indexOf(id) + 1 === posicion;
    sumar(por, p.habilidad, acierto);
    return {
      id,
      emoji: p.emoji,
      descripcion: p.descripcion,
      dice: p.dice ?? null,
      llegada: p.llegada,
      prioritaria: p.prioritaria,
      posicion,
      acierto,
      motivo: p.motivo,
      fuente: p.fuente,
      habilidad: p.habilidad,
    };
  });
  return { detalle: { orden_correcto: correcto, personas, regla: item.regla, fuentes: item.fuentes }, por };
}

// Juegos con contenido -------------------------------------------------------------------------------

type Juego = "que_le_falto" | "termometro" | "la_fila";

const JUEGOS: Record<Juego, { publico: { id: string }; calificar: (entrada: Record<string, unknown>) => Calificacion }> = {
  que_le_falto: {
    publico: queLeFalto,
    calificar: (e) => calificarQueLeFalto(queLeFaltoContenido as ContenidoQueLeFalto, lista(e.marcadas)),
  },
  termometro: {
    publico: termometro,
    calificar: (e) => calificarTermometro(termometroContenido as ContenidoTermometro, lista(e.elegidas)),
  },
  la_fila: {
    publico: laFila,
    calificar: (e) => calificarLaFila(laFilaContenido as ContenidoLaFila, lista(e.orden)),
  },
};

function lista(x: unknown): string[] {
  if (!Array.isArray(x) || !x.every((v) => typeof v === "string")) throw new RespuestaInvalida("Revisa los datos enviados.");
  return x;
}

const esJuego = (x: string): x is Juego => x in JUEGOS;

function leerMomento(x: unknown): Momento | null {
  return x === "calentamiento" || x === "reto" || x === "bonus" ? x : null;
}

// Pregunta del Manual -----------------------------------------------------------------------------------

type PreguntaFalsa = { pregunta: Pregunta; resultado: Omit<ResultadoPregunta, "correcta"> };

/** Cinco preguntas: verdadero o falso, frase entre «…», frase entre comillas "…", caso corto y escena con imagen. */
export const PREGUNTAS_FALSAS: readonly PreguntaFalsa[] = [
  {
    pregunta: {
      id: "m-derechos-01",
      tipo: "verdadero_falso",
      enunciado: "Para presentar una petición, la ciudadanía necesita una persona apoderada que la represente.",
      opciones: ["Verdadero", "Falso"],
      habilidad: "gestion_peticiones",
    },
    resultado: {
      indice_correcto: 1,
      explicacion:
        "Falso. Presentar peticiones es un derecho: se puede hacer de forma verbal, escrita o por medios virtuales, sin necesidad de una persona apoderada.",
      fuentes: [
        {
          tipo: "manual",
          referencia: "Manual de Servicio a la Ciudadanía V3, capítulo I, página 7",
          texto:
            "Presentar peticiones y solicitudes de forma verbal, escrita o por medios virtuales, en los horarios de atención publicados por la entidad y sin necesidad de contar con una persona apoderada para su representación.",
          capitulo: "I",
          pagina: 7,
          pagina_pdf: 7,
          entrada: "I-derechos",
          cita: 2,
        },
      ],
    },
  },
  {
    pregunta: {
      id: "m-presencial-01",
      tipo: "opcion_multiple",
      enunciado: "Una ciudadana se sienta en tu módulo. ¿Con qué frase empiezas la atención?",
      opciones: [
        "«Siguiente. La cédula, por favor.»",
        "«Buenos días. Mi nombre es Andrea Ruiz. ¿En qué le puedo servir?»",
        "«¿Sí? ¿Qué necesita?»",
        "«Hola. Espere que termino esto y ya la atiendo.»",
      ],
      habilidad: "empatia",
    },
    resultado: {
      indice_correcto: 1,
      explicacion:
        "El protocolo presencial pide saludar («Buenos días»), decir su nombre y apellido y preguntar «¿En qué le puedo servir?». Así la persona sabe quién la atiende y que tiene toda su atención.",
      fuentes: [
        {
          tipo: "manual",
          referencia: "Manual de Servicio a la Ciudadanía V3, capítulo II, página 8",
          texto: "Saludar diciendo: “Buenos días/tardes/noches”",
          capitulo: "II",
          pagina: 8,
          pagina_pdf: 32,
          entrada: "II-presencial",
          cita: 1,
        },
      ],
    },
  },
  {
    pregunta: {
      id: "m-turnos-01",
      tipo: "opcion_multiple",
      enunciado:
        "Todas las sillas prioritarias de la sala están ocupadas y entra un señor mayor con bastón. ¿Qué haces?",
      opciones: [
        "Pides con amabilidad que le cedan una de las otras sillas.",
        "Le pides que espere de pie hasta que se desocupe una silla prioritaria.",
        "Le das un turno regular, porque ya no quedan sillas prioritarias.",
        "Le sugieres que vuelva en un horario con menos gente.",
      ],
      habilidad: "empatia",
    },
    resultado: {
      indice_correcto: 0,
      explicacion:
        "Cuando las sillas prioritarias se llenan, el Manual pide ceder las otras sillas a los grupos con atención prioritaria, como las personas mayores.",
      fuentes: [
        {
          tipo: "manual",
          referencia: "Manual de Servicio a la Ciudadanía V3, capítulo II, página 10",
          texto: "Cuando las sillas prioritarias se ocupen, se deben ceder las otras sillas a los grupos poblacionales definidos.",
          capitulo: "II",
          pagina: 10,
          pagina_pdf: 34,
          entrada: "II-turnos-prioritarios",
          cita: 6,
        },
      ],
    },
  },
  {
    pregunta: {
      id: "i-fila-prioritaria",
      tipo: "opcion_multiple",
      enunciado:
        "Mira la escena: la servidora va a llamar al siguiente turno. ¿A quiénes de esta fila les corresponde atención prioritaria?",
      imagen: {
        url: "/preguntas/fila-prioritaria.webp",
        alt: "Una fila frente a una ventanilla de atención. En la fila esperan una mujer embarazada, un señor mayor con bastón, una persona en silla de ruedas y un joven con audífonos de diadema que mira su celular. Detrás de la ventanilla, la servidora levanta la mano para llamar al siguiente turno.",
        credito: "Imagen generada con IA (Gemini 3.1 Flash Image)",
      },
      opciones: [
        "Solo a la persona en silla de ruedas.",
        "A la mujer embarazada, al señor mayor y a la persona en silla de ruedas.",
        "A todas las personas de la fila, en el orden en que llegaron.",
        "Al señor mayor y a la persona en silla de ruedas, pero no a la mujer embarazada.",
      ],
      habilidad: "empatia",
    },
    resultado: {
      indice_correcto: 1,
      explicacion:
        "Las personas gestantes, las personas mayores y las personas con discapacidad tienen derecho a atención especial y prioritaria. Por lo que muestra la escena, el joven de los audífonos no hace parte de esos grupos.",
      fuentes: [
        {
          tipo: "manual",
          referencia: "Manual de Servicio a la Ciudadanía V3, capítulo II, página 9",
          texto: "Mujeres en estado de embarazo, lactantes o personas con niños o niñas de primera infancia.",
          capitulo: "II",
          pagina: 9,
          pagina_pdf: 33,
          entrada: "II-turnos-prioritarios",
          cita: 3,
        },
      ],
    },
  },
  {
    pregunta: preguntaEjemplo as Pregunta,
    resultado: {
      indice_correcto: resultadoEjemplo.indice_correcto,
      explicacion: resultadoEjemplo.explicacion,
      fuentes: resultadoEjemplo.fuentes as Fuente[],
    },
  },
];

// Estado ---------------------------------------------------------------------------------------------------

/** Estado del servidor falso. `reiniciarJuegosFalsos()` en cada prueba que dependa de él. */
export const juegosFalsos = {
  /** Siguiente pregunta que entrega GET /v1/preguntas/siguiente (rota entre las cinco). */
  turno: 0,
  /** Ítems ya calificados: la segunda vez el resultado dice repetido: true (como «ya lo jugó esta semana»). */
  jugados: new Set<string>(),
};

export function reiniciarJuegosFalsos(): void {
  juegosFalsos.turno = 0;
  juegosFalsos.jugados = new Set();
}

export const manejadoresJuegos = [
  http.get("*/v1/juegos/:juego/siguiente", ({ request, params }) => {
    const negado = negar(request, ["usuario"]);
    if (negado) return negado;
    const juego = String(params.juego);
    if (!esJuego(juego)) return error("NO_ENCONTRADO", SIN_CASOS, 404);
    return HttpResponse.json(JUEGOS[juego].publico);
  }),

  http.post("*/v1/juegos/pregunta_manual/leccion", async ({ request }) => {
    const negado = negar(request, ["usuario"]);
    if (negado) return negado;
    const cuerpo = (await request.json().catch(() => null)) as { preguntas?: unknown; momento?: unknown } | null;
    if (!cuerpo || !Array.isArray(cuerpo.preguntas) || cuerpo.preguntas.length === 0) {
      return error("VALIDACION", "Revisa el campo preguntas: la lección necesita al menos una pregunta.", 422);
    }
    return HttpResponse.json({ ...leccionResultado, momento: leerMomento(cuerpo.momento) });
  }),

  http.post("*/v1/juegos/:juego/:itemId/respuesta", async ({ request, params }) => {
    const negado = negar(request, ["usuario"]);
    if (negado) return negado;
    const juego = String(params.juego);
    const itemId = String(params.itemId);
    if (!esJuego(juego) || JUEGOS[juego].publico.id !== itemId) {
      return error("NO_ENCONTRADO", "Ese caso no existe o ya no está disponible.", 404);
    }
    const entrada = ((await request.json().catch(() => null)) ?? {}) as Record<string, unknown>;
    let calificacion: Calificacion;
    try {
      calificacion = JUEGOS[juego].calificar(entrada);
    } catch (e) {
      if (e instanceof RespuestaInvalida) return error("VALIDACION", e.message, 422);
      throw e;
    }
    const aciertos = [...calificacion.por.values()].flat().filter(Boolean).length;
    const total = [...calificacion.por.values()].flat().length;
    const clave = `${juego}/${itemId}`;
    const repetido = juegosFalsos.jugados.has(clave);
    juegosFalsos.jugados.add(clave);
    return HttpResponse.json({
      juego,
      item_id: itemId,
      momento: leerMomento(entrada.momento),
      aciertos,
      total,
      ...calificacion.detalle,
      habilidades: avance(calificacion.por),
      repetido,
    });
  }),

  http.get("*/v1/preguntas/siguiente", ({ request }) => {
    const negado = negar(request, ["usuario"]);
    if (negado) return negado;
    const falsa = PREGUNTAS_FALSAS[juegosFalsos.turno % PREGUNTAS_FALSAS.length]!;
    juegosFalsos.turno += 1;
    return HttpResponse.json(falsa.pregunta);
  }),

  http.post("*/v1/preguntas/:preguntaId/respuesta", async ({ request, params }) => {
    const negado = negar(request, ["usuario"]);
    if (negado) return negado;
    const falsa = PREGUNTAS_FALSAS.find((p) => p.pregunta.id === params.preguntaId);
    if (!falsa) return error("NO_ENCONTRADO", "Esa pregunta no existe o ya no está disponible.", 404);
    const { elegida } = ((await request.json().catch(() => null)) ?? {}) as { elegida?: unknown };
    if (typeof elegida !== "number" || !Number.isInteger(elegida) || elegida < 0 || elegida >= falsa.pregunta.opciones.length) {
      return error("VALIDACION", "Revisa el campo elegida: esa opción no existe en la pregunta.", 422);
    }
    const resultado: ResultadoPregunta = { correcta: elegida === falsa.resultado.indice_correcto, ...falsa.resultado };
    return HttpResponse.json(resultado);
  }),
];

/**
 * Casos de «La sede». Todos son ficticios y salen del Manual de Servicio a la Ciudadanía V3
 * (las páginas son las impresas de cada capítulo). Cada caso tiene dos decisiones; cada opción
 * muestra lo que pasa (ejemplo positivo o negativo) y por qué, con su cita.
 */
import type { Visitante } from "./sprites";

export type ModoSala = "espera" | "alarma" | "molesta" | "calma";
export type Quien = "cdn" | "laura" | "piensa" | "colega" | "abuela" | "senor";

export type Fx = {
  sala?: ModoSala;
  laura?: "normal" | "tensa" | "brava" | "respira" | "calma" | "amable";
  colega?: "normal" | "alarma" | "feliz";
  cdn?: "normal" | "brava" | "furiosa" | "suave" | "feliz" | "confundida";
  pantalla?: "normal" | "caida";
  cae?: boolean;
  animo?: number;
};

export type Paso =
  | { t: "pausa"; dur: number; fx?: Fx }
  | { t: "camina"; dur: number; fx?: Fx }
  | { t: "dice"; who: Quien; txt: string; fx?: Fx; veredicto?: boolean }
  | { t: "respira"; dur: number; segs: [number, string][]; fx?: Fx }
  | { t: "menu"; m: number }
  | { t: "fin" };

export type Opcion = { label: string; ok: boolean; fb: string; pasos: Paso[] };
export type Menu = { q: string; ops: Opcion[] };

export type Caso = {
  id: string;
  titulo: string;
  eje: "Socioemocional" | "Técnica" | "Estratégica";
  habilidad: string;
  descripcion: string;
  medidor: string;
  visitante: Visitante | null;
  nombreVisitante: string;
  intro: Paso[];
  menus: Menu[];
  cierre: { titulo: string; leccion: string; fuente: string };
};

export const CASOS: Caso[] = [
  {
    id: "no-es-personal",
    titulo: "No es personal",
    eje: "Socioemocional",
    habilidad: "Autocuidado y manejo del conflicto",
    descripcion: "Una ciudadana llega brava después de hora y media de espera. Laura siente el golpe.",
    medidor: "Ánimo de la ciudadana",
    visitante: { pelo: "#1b1820", ropa: "#2a3550", piel: "#f3cba8" },
    nombreVisitante: "CIUDADANA",
    intro: [
      { t: "pausa", dur: 900, fx: { sala: "espera", animo: 25 } },
      { t: "camina", dur: 1400 },
      {
        t: "dice",
        who: "cdn",
        txt: "¡Llevo hora y media aquí parada y nadie me para bolas!",
        fx: { cdn: "brava", laura: "tensa", sala: "alarma", colega: "alarma", animo: 15 },
      },
    ],
    menus: [
      {
        q: "¿Qué hace Laura?",
        ops: [
          {
            label: "Contestarle de una",
            ok: false,
            fb: "ASÍ NO · «No grite» sube el conflicto · Manual III-2.7, p. 60",
            pasos: [
              { t: "dice", who: "laura", txt: "¡Señora, no me grite!", fx: { laura: "brava" } },
              { t: "dice", who: "cdn", txt: "¡Y encima me regaña!", fx: { cdn: "furiosa", sala: "molesta", animo: 5 }, veredicto: true },
            ],
          },
          {
            label: "Respirar tres veces",
            ok: true,
            fb: "¡BIEN! · Reconoce la emoción y respira · Manual III-2.6, p. 57",
            pasos: [
              { t: "respira", dur: 3200, segs: [[0, "Respira… "], [700, "uno… "], [1400, "dos… "], [2100, "tres."]], fx: { laura: "respira" } },
              { t: "dice", who: "piensa", txt: "Me siento tensa, pero puedo manejar esto. No es personal.", fx: { laura: "calma" }, veredicto: true },
            ],
          },
          {
            label: "Hacerse la que no oye",
            ok: false,
            fb: "ASÍ NO · Primero hay que escucharla · Manual III-2.7, p. 59",
            pasos: [{ t: "dice", who: "cdn", txt: "¿Y me va a ignorar o qué?", fx: { cdn: "furiosa", sala: "molesta", animo: 5 }, veredicto: true }],
          },
        ],
      },
      {
        q: "¿Qué le dice?",
        ops: [
          {
            label: "«Cálmese, señora.»",
            ok: false,
            fb: "ASÍ NO · «Cálmese» sube el conflicto · Manual III-2.7, p. 60",
            pasos: [
              { t: "dice", who: "laura", txt: "Cálmese, señora." },
              { t: "dice", who: "cdn", txt: "¿Que me calme? ¡Lo que me faltaba!", fx: { cdn: "furiosa", sala: "molesta", colega: "alarma", animo: 5 }, veredicto: true },
            ],
          },
          {
            label: "«Entiendo su molestia…»",
            ok: true,
            fb: "¡BIEN! · Valida su molestia y ofrece ayuda · Manual III-2.7, p. 60",
            pasos: [
              { t: "dice", who: "laura", txt: "Entiendo su molestia. Estoy aquí para ayudarle. ¿Qué trámite viene a hacer?", fx: { laura: "amable" } },
              { t: "dice", who: "cdn", txt: "Bueno… es que llevo mucho rato. Vengo a actualizar mis datos.", fx: { cdn: "suave", sala: "calma", colega: "feliz", animo: 85 }, veredicto: true },
            ],
          },
          {
            label: "«Yo no tengo la culpa.»",
            ok: false,
            fb: "ASÍ NO · Discutir quién tiene la razón no ayuda · Manual III-2.7, p. 60",
            pasos: [
              { t: "dice", who: "laura", txt: "Yo no tengo la culpa.", fx: { laura: "brava" } },
              { t: "dice", who: "cdn", txt: "¡Pues alguien la tendrá!", fx: { cdn: "furiosa", sala: "molesta", animo: 5 }, veredicto: true },
            ],
          },
        ],
      },
    ],
    cierre: {
      titulo: "¡No es personal!",
      leccion: "Primero respira. Después escucha. La molestia es con la espera, no contigo.",
      fuente: "Manual de Servicio a la Ciudadanía V3, cap. III, 2.6 y 2.7 (pp. 57 a 60).",
    },
  },
  {
    id: "y-eso-que-significa",
    titulo: "¿Y eso qué significa?",
    eje: "Técnica",
    habilidad: "Lenguaje claro y gestión de peticiones",
    descripcion: "Un señor pregunta por una petición que radicó. La respuesta tiene que entenderse a la primera.",
    medidor: "Ánimo del ciudadano",
    visitante: { pelo: "#9aa0a6", ropa: "#7a4b2a", piel: "#e0a87c", corto: true },
    nombreVisitante: "CIUDADANO",
    intro: [
      { t: "pausa", dur: 900, fx: { sala: "espera", animo: 45 } },
      { t: "camina", dur: 1400 },
      { t: "dice", who: "cdn", txt: "Buenas, señorita. Radiqué una petición la semana pasada. ¿Cómo va eso?", fx: { cdn: "normal" } },
    ],
    menus: [
      {
        q: "¿Cómo le explica Laura?",
        ops: [
          {
            label: "«Está en trámite de radicación.»",
            ok: false,
            fb: "ASÍ NO · Evite los tecnicismos · Manual cap. II, p. 12",
            pasos: [
              { t: "dice", who: "laura", txt: "Su solicitud se encuentra en trámite de radicación conforme a la normatividad vigente." },
              { t: "dice", who: "cdn", txt: "¿Ah? ¿Y eso qué significa?", fx: { cdn: "confundida", animo: 25 }, veredicto: true },
            ],
          },
          {
            label: "«Ya quedó registrada…»",
            ok: true,
            fb: "¡BIEN! · Claro y con el tiempo de espera · Manual cap. II, p. 12",
            pasos: [
              { t: "dice", who: "laura", txt: "Ya quedó registrada. La respuesta le llega al correo en máximo 15 días hábiles.", fx: { laura: "amable" } },
              { t: "dice", who: "cdn", txt: "Ah, listo. ¿Y si me toca preguntar otra vez?", fx: { cdn: "feliz", animo: 65 }, veredicto: true },
            ],
          },
          {
            label: "«Eso se demora lo que se demore.»",
            ok: false,
            fb: "ASÍ NO · Diga qué sigue y cuánto tarda · Manual cap. II, p. 12",
            pasos: [
              { t: "dice", who: "laura", txt: "Eso se demora lo que se demore, señor." },
              { t: "dice", who: "cdn", txt: "¿Y entonces qué hago? ¿Vengo todos los días?", fx: { cdn: "brava", animo: 20 }, veredicto: true },
            ],
          },
        ],
      },
      {
        q: "¿Qué más le dice?",
        ops: [
          {
            label: "«Búsquelo en la página.»",
            ok: false,
            fb: "ASÍ NO · No lo deje con la tarea a medias · Manual cap. II, p. 12",
            pasos: [
              { t: "dice", who: "laura", txt: "Búsquelo en la página web." },
              { t: "dice", who: "cdn", txt: "¿Cuál página? Yo no manejo eso.", fx: { cdn: "confundida", animo: 35 }, veredicto: true },
            ],
          },
          {
            label: "«Anote este número… ¿Le quedó claro?»",
            ok: true,
            fb: "¡BIEN! · Confirma que quedó claro y qué sigue · Manual cap. II, p. 12",
            pasos: [
              { t: "dice", who: "laura", txt: "Anote este número: 2026-0142. Con él pregunta aquí o por teléfono. ¿Le quedó claro?", fx: { laura: "amable" } },
              { t: "dice", who: "cdn", txt: "Clarísimo. ¡Gracias, señorita!", fx: { cdn: "feliz", sala: "calma", colega: "feliz", animo: 90 }, veredicto: true },
            ],
          },
          {
            label: "«Listo, siga.»",
            ok: false,
            fb: "ASÍ NO · Verifique que entendió · Manual cap. II, p. 4",
            pasos: [
              { t: "dice", who: "laura", txt: "Listo, siga. ¡Siguiente!" },
              { t: "dice", who: "cdn", txt: "¿Y el número? Me voy sin saber nada.", fx: { cdn: "brava", animo: 30 }, veredicto: true },
            ],
          },
        ],
      },
    ],
    cierre: {
      titulo: "¡Se entendió!",
      leccion: "Sin tecnicismos: qué pasó, cuánto tarda y cómo seguir. Y confirma que quedó claro.",
      fuente: "Manual de Servicio a la Ciudadanía V3, cap. II, pp. 4 y 12. Plazo de 15 días hábiles: Ley 1755 de 2015, art. 14.",
    },
  },
  {
    id: "se-cayo-el-sistema",
    titulo: "Se cayó el sistema",
    eje: "Estratégica",
    habilidad: "Manejo de la sala",
    descripcion: "La sede está llena y el sistema de turnos se cae. Toda la sala mira a Laura.",
    medidor: "Calma de la sala",
    visitante: { pelo: "#4a2c1a", ropa: "#2f9e8f", piel: "#f1c6a3" },
    nombreVisitante: "CIUDADANA",
    intro: [
      { t: "pausa", dur: 900, fx: { sala: "espera", animo: 50 } },
      { t: "camina", dur: 1400 },
      { t: "pausa", dur: 900, fx: { pantalla: "caida", sala: "alarma", colega: "alarma", laura: "tensa", animo: 30 } },
      { t: "dice", who: "cdn", txt: "¿Y ahora qué? ¿Se cayó eso?", fx: { cdn: "confundida" } },
    ],
    menus: [
      {
        q: "¿Qué hace Laura?",
        ops: [
          {
            label: "Esperar callada a que vuelva",
            ok: false,
            fb: "ASÍ NO · Hay que informar de inmediato · Manual III-2.2, p. 54",
            pasos: [
              { t: "pausa", dur: 900 },
              { t: "dice", who: "senor", txt: "¡Llevamos un rato y nadie dice nada!", fx: { sala: "molesta", animo: 10 }, veredicto: true },
            ],
          },
          {
            label: "Avisar ya qué está pasando",
            ok: true,
            fb: "¡BIEN! · Informa de inmediato y con honestidad · Manual III-2.2, p. 54",
            pasos: [
              { t: "dice", who: "laura", txt: "En este momento estamos presentando una falla temporal en el sistema. Le pido un momento mientras gestionamos una solución.", fx: { laura: "amable" } },
              { t: "dice", who: "cdn", txt: "Bueno, por lo menos avisan.", fx: { cdn: "suave", sala: "espera", colega: "normal", animo: 55 }, veredicto: true },
            ],
          },
          {
            label: "Decir que vuelvan mañana",
            ok: false,
            fb: "ASÍ NO · Primero ofrezca opciones · Manual III-2.2, p. 54",
            pasos: [
              { t: "dice", who: "laura", txt: "Se cayó el sistema. Vuelvan mañana." },
              { t: "dice", who: "cdn", txt: "¿Mañana? ¡Pedí el día en el trabajo!", fx: { cdn: "brava", sala: "molesta", animo: 10 }, veredicto: true },
            ],
          },
        ],
      },
      {
        q: "¿Qué le ofrece?",
        ops: [
          {
            label: "«No sé cuándo vuelve, toca esperar.»",
            ok: false,
            fb: "ASÍ NO · Ofrezca alternativas · Manual III-2.2, p. 54",
            pasos: [
              { t: "dice", who: "laura", txt: "No sé cuándo vuelve. Toca esperar." },
              { t: "dice", who: "cdn", txt: "¿Y si son tres horas?", fx: { cdn: "brava", sala: "molesta", animo: 25 }, veredicto: true },
            ],
          },
          {
            label: "«Esperar, otra cita o respuesta por correo.»",
            ok: true,
            fb: "¡BIEN! · Le da opciones y avisa al líder · Manual III-2.2, p. 54",
            pasos: [
              { t: "dice", who: "laura", txt: "Puede esperar, le agendo otra cita o le respondemos por correo. ¿Qué prefiere?", fx: { laura: "amable" } },
              { t: "dice", who: "cdn", txt: "Mejor por correo. ¡Así sí!", fx: { cdn: "feliz", animo: 75 } },
              { t: "dice", who: "colega", txt: "Ya le aviso al líder del punto para que reporte la falla.", fx: { colega: "feliz", sala: "calma", animo: 90 }, veredicto: true },
            ],
          },
          {
            label: "«Llame a la línea, allá le ayudan.»",
            ok: false,
            fb: "ASÍ NO · Pregúntele qué prefiere · Manual III-2.2, p. 54",
            pasos: [
              { t: "dice", who: "laura", txt: "Llame a la línea, allá le ayudan." },
              { t: "dice", who: "cdn", txt: "¿Vine hasta acá para que me manden a llamar?", fx: { cdn: "brava", animo: 25 }, veredicto: true },
            ],
          },
        ],
      },
    ],
    cierre: {
      titulo: "¡Sala en calma!",
      leccion: "Si se cae el sistema: avisa de una vez, ofrece opciones y reporta la falla.",
      fuente: "Manual de Servicio a la Ciudadanía V3, cap. III, 2.2 «Caída de canales tecnológicos» (p. 54).",
    },
  },
  {
    id: "emergencia-en-la-sala",
    titulo: "Emergencia en la sala",
    eje: "Estratégica",
    habilidad: "Protocolos y manejo de la sala",
    descripcion: "Un señor se siente mal en la sala de espera y se está desmayando. Hay que actuar rápido y sin pánico.",
    medidor: "Calma de la sala",
    visitante: null,
    nombreVisitante: "",
    intro: [
      { t: "pausa", dur: 1100, fx: { sala: "espera", animo: 60 } },
      { t: "pausa", dur: 700, fx: { cae: true, sala: "alarma", colega: "alarma", laura: "tensa", animo: 20 } },
      { t: "dice", who: "abuela", txt: "¡Ay, el señor se siente mal! ¡Se está desmayando!" },
    ],
    menus: [
      {
        q: "¿Qué hace Laura primero?",
        ops: [
          {
            label: "Que todos se acerquen a ayudar",
            ok: false,
            fb: "ASÍ NO · Evite aglomeraciones: necesita espacio y aire · Manual III-2.9, p. 66",
            pasos: [
              { t: "dice", who: "laura", txt: "¡Todos, vengan a ayudar!" },
              { t: "dice", who: "abuela", txt: "¡Uy, no lo dejan ni respirar!", fx: { sala: "molesta", animo: 10 }, veredicto: true },
            ],
          },
          {
            label: "Pedir espacio y llamar al 123",
            ok: true,
            fb: "¡BIEN! · Calma, espacio y línea 123 · Manual III-2.9, p. 66",
            pasos: [
              { t: "dice", who: "laura", txt: "Por favor, denle espacio al señor. Compañero, llame al 123 y avise al brigadista.", fx: { laura: "amable" } },
              { t: "dice", who: "colega", txt: "Aló, 123: un señor se siente mal y casi se desmaya en el punto de atención. Le doy la dirección exacta y lo que vimos.", fx: { colega: "normal", animo: 45 }, veredicto: true },
            ],
          },
          {
            label: "Darle agua y una pastilla",
            ok: false,
            fb: "ASÍ NO · No dé medicamentos ni alimentos · Manual III-2.9, p. 66",
            pasos: [
              { t: "dice", who: "laura", txt: "¡Tráiganle agua y una pastilla!" },
              { t: "dice", who: "colega", txt: "¡No! Sin saber qué tiene no le podemos dar nada.", fx: { colega: "alarma", animo: 15 }, veredicto: true },
            ],
          },
        ],
      },
      {
        q: "¿Y qué le dice a la sala?",
        ops: [
          {
            label: "«Esto parece un infarto.»",
            ok: false,
            fb: "ASÍ NO · No especule sobre la causa · Manual III-2.9, p. 66",
            pasos: [
              { t: "dice", who: "laura", txt: "Esto parece un infarto." },
              { t: "dice", who: "abuela", txt: "¡Ay, Dios mío! ¿Tan grave es?", fx: { sala: "alarma", animo: 15 }, veredicto: true },
            ],
          },
          {
            label: "«Ya viene ayuda. Les vamos contando.»",
            ok: true,
            fb: "¡BIEN! · Informa breve, con voz calmada · Manual III-2.9, pp. 66 y 67",
            pasos: [
              { t: "dice", who: "laura", txt: "Tranquilos, ya viene la ayuda médica. La atención se demora un poco; les vamos contando.", fx: { laura: "amable" } },
              { t: "dice", who: "senor", txt: "Listo, señorita. Aquí esperamos.", fx: { sala: "calma", colega: "feliz", animo: 90 }, veredicto: true },
            ],
          },
          {
            label: "Seguir atendiendo como si nada",
            ok: false,
            fb: "ASÍ NO · Mantenga informada a la sala · Manual III-2.9, p. 67",
            pasos: [
              { t: "dice", who: "laura", txt: "¡Siguiente turno!" },
              { t: "dice", who: "senor", txt: "¿Y nadie nos va a decir qué pasa?", fx: { sala: "molesta", animo: 20 }, veredicto: true },
            ],
          },
        ],
      },
    ],
    cierre: {
      titulo: "¡Ayuda en camino!",
      leccion: "Calma, espacio y 123. Primeros auxilios solo si tienes capacitación certificada.",
      fuente: "Manual de Servicio a la Ciudadanía V3, cap. III, 2.9 «Enfermedades de aparición súbita» (pp. 66 y 67).",
    },
  },
];

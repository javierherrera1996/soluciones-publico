// @vitest-environment jsdom
// Juegos rápidos (/jugar y sus cuatro juegos) contra los manejadores de MSW de mocks/juegos.ts.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import laFila from "../../../contratos/ejemplos/juego_la_fila.json";
import termometro from "../../../contratos/ejemplos/juego_termometro.json";
import { reiniciarJuegosFalsos } from "../../mocks/juegos";
import { manejadores } from "../../mocks/manejadores";
import { crearClienteApi } from "../lib/api";
import { URL_API } from "../practica/pruebas-utiles";
import { Rutas } from "../Rutas";
import { TOKEN_SIMULADO, type FuenteSesion } from "../sesion/fuentes";
import { ProveedorSesion } from "../sesion/sesion";

const servidor = setupServer(...manejadores);
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
beforeEach(() => {
  reiniciarJuegosFalsos();
  enviados.length = 0;
});
afterEach(() => {
  cleanup();
  servidor.resetHandlers();
});
afterAll(() => servidor.close());

/** Cada POST que la app manda (ruta y cuerpo), para revisar el momento y las preguntas de la lección. */
const enviados: Array<{ ruta: string; cuerpo: unknown }> = [];
servidor.events.on("request:start", async ({ request }) => {
  if (request.method !== "POST") return;
  enviados.push({ ruta: new URL(request.url).pathname, cuerpo: await request.clone().json() });
});

/** La sesión del día es de otro agente: aquí una página de prueba muestra a qué volvió el juego. */
function SesionDePrueba() {
  const { search } = useLocation();
  return <p>Sesión de prueba {search}</p>;
}

/** Como abrirApp (practica/pruebas-utiles.tsx), con /sesion de prueba. */
function abrir(ruta: string) {
  const clienteQuery = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false }, mutations: { retry: false } },
  });
  const fuente: FuenteSesion = {
    leer: async () => ({ usuarioId: TOKEN_SIMULADO.usuario, token: TOKEN_SIMULADO.usuario }),
    escuchar: () => () => {},
    cerrar: async () => {},
  };
  const api = crearClienteApi({ baseUrl: URL_API, obtenerToken: async () => TOKEN_SIMULADO.usuario });
  render(
    <QueryClientProvider client={clienteQuery}>
      <ProveedorSesion fuente={fuente} api={api}>
        <MemoryRouter initialEntries={[ruta]}>
          <Routes>
            <Route path="/sesion" element={<SesionDePrueba />} />
            <Route path="*" element={<Rutas />} />
          </Routes>
        </MemoryRouter>
      </ProveedorSesion>
    </QueryClientProvider>,
  );
}

const noEncontrado = (mensaje: string) =>
  HttpResponse.json({ error: { codigo: "NO_ENCONTRADO", mensaje, reintentable: false } }, { status: 404 });

const boton = (nombre: string | RegExp) => screen.getByRole("button", { name: nombre });

describe("/jugar", () => {
  it("muestra los cuatro juegos con su tipo y lo que entrenan, y el menú tiene «Practicar»", async () => {
    abrir("/jugar");
    expect(await screen.findByRole("heading", { level: 1, name: "Practicar" })).toBeTruthy();
    for (const nombre of ["Pregunta del Manual", "¿Qué le faltó?", "Termómetro", "La fila"]) {
      expect(screen.getByRole("heading", { level: 2, name: nombre })).toBeTruthy();
    }
    expect(screen.getAllByText("Decidir")).toHaveLength(1);
    expect(screen.getAllByText("Manejo de conflicto").length).toBeGreaterThan(0);
    expect(screen.getAllByRole("link", { name: "Practicar" }).length).toBeGreaterThan(0);

    fireEvent.click(boton("Jugar La fila"));
    expect(await screen.findByText(laFila.contexto)).toBeTruthy();
  });
});

describe("¿Qué le faltó?", () => {
  it("marca lo que faltó, revisa y muestra cada opción con su estado y el Manual", async () => {
    abrir("/jugar/que-le-falto");
    expect(await screen.findByText(/Pedí permiso para hacer la novena/)).toBeTruthy();
    expect(screen.getByText("Caso ficticio")).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Respuesta de tu colega" })).toBeTruthy();

    const fecha = boton("Cuándo le van a responder");
    fireEvent.click(fecha);
    expect(fecha.getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(boton("Quién revisa la solicitud"));
    fireEvent.click(boton("Revisar"));

    expect(await screen.findByRole("heading", { name: "Casi… 3 de 5" })).toBeTruthy();
    expect(screen.getByText("Faltaba y no lo marcaste")).toBeTruthy();
    expect(screen.getByText("Faltaba")).toBeTruthy();
    expect(screen.getAllByText("Sí lo tenía")).toHaveLength(3);
    expect(screen.getByText("Lo dice el Manual, p. 12, cap. II")).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Así queda completa" })).toBeTruthy();
    expect(screen.getByText("Gestión de peticiones")).toBeTruthy();
    expect(enviados.at(-1)).toEqual({
      ruta: "/v1/juegos/que_le_falto/qlf-004/respuesta",
      cuerpo: { marcadas: ["fecha", "quien"], momento: null },
    });
    expect(boton("Jugar otra vez")).toBeTruthy();
    expect(boton("Volver a jugar")).toBeTruthy();
  });

  it("desde la sesión manda el momento, avisa si ya lo jugó y vuelve a /sesion?hecho=", async () => {
    abrir("/jugar/que-le-falto?momento=calentamiento&habilidad=empatia");
    await screen.findByText(/Pedí permiso/);
    fireEvent.click(boton("Revisar"));
    expect(await screen.findByRole("heading", { name: /de 5/ })).toBeTruthy();
    expect(enviados.at(-1)?.cuerpo).toEqual({ marcadas: [], momento: "calentamiento" });
    fireEvent.click(boton("Continuar"));
    expect(await screen.findByText("Sesión de prueba ?hecho=calentamiento")).toBeTruthy();
  });

  it("con NO_ENCONTRADO muestra el mensaje y vuelve a /jugar", async () => {
    servidor.use(http.get("*/v1/juegos/que_le_falto/siguiente", () => noEncontrado("Por hoy ya jugaste todos los casos de este juego. Vuelve mañana.")));
    abrir("/jugar/que-le-falto");
    expect(await screen.findByText("Por hoy ya jugaste todos los casos de este juego. Vuelve mañana.")).toBeTruthy();
    fireEvent.click(boton("Volver a jugar"));
    expect(await screen.findByRole("heading", { level: 1, name: "Practicar" })).toBeTruthy();
  });

  it("la segunda partida avisa que ya lo había jugado", async () => {
    abrir("/jugar/que-le-falto");
    await screen.findByText(/Pedí permiso/);
    fireEvent.click(boton("Revisar"));
    fireEvent.click(await screen.findByRole("button", { name: "Jugar otra vez" }));
    await waitFor(() => expect(boton("Revisar")).toBeTruthy());
    fireEvent.click(boton("Revisar"));
    expect(await screen.findByText(/no suma de nuevo/)).toBeTruthy();
  });
});

describe("Termómetro", () => {
  const nodo = (id: string) => termometro.nodos.find((n) => n.id === id)!;
  const texto = (nodoId: string, opcionId: string) => nodo(nodoId).opciones.find((o) => o.id === opcionId)!.texto;

  it("el ánimo se mueve con cada respuesta y al final muestra cada decisión", async () => {
    abrir("/jugar/termometro?momento=reto");
    expect(await screen.findByText(nodo("t1").ciudadano)).toBeTruthy();
    const medidor = () => document.querySelector('[role="meter"]')!;
    expect(medidor().getAttribute("aria-valuenow")).toBe("15");
    expect(screen.getByText("Muy molesto")).toBeTruthy();

    fireEvent.click(boton(texto("t1", "a")));
    expect(await screen.findByText(nodo("t2-mejor").ciudadano)).toBeTruthy();
    expect(medidor().getAttribute("aria-valuenow")).toBe("40");
    expect(screen.getByText("+25")).toBeTruthy();

    fireEvent.click(boton(texto("t2-mejor", "c")));
    fireEvent.click(await screen.findByRole("button", { name: texto("t3-peor", "a") }));

    expect(await screen.findByRole("heading", { name: "Casi: no llegó a la meta" })).toBeTruthy();
    expect(medidor().getAttribute("aria-valuenow")).toBe("68");
    const decisiones = screen.getAllByRole("listitem").filter((li) => li.className.includes("decision"));
    expect(decisiones).toHaveLength(3);
    expect(within(decisiones[1]!).getByText("Había una mejor")).toBeTruthy();
    expect(within(decisiones[1]!).getByText("Mejor:")).toBeTruthy();
    expect(within(decisiones[0]!).getByText("La mejor")).toBeTruthy();
    expect(within(decisiones[0]!).getByText("Lo dice el Manual, p. 60, cap. III")).toBeTruthy();
    expect(enviados.at(-1)).toEqual({
      ruta: "/v1/juegos/termometro/term-001/respuesta",
      cuerpo: { elegidas: ["a", "c", "a"], momento: "reto" },
    });
    fireEvent.click(boton("Continuar"));
    expect(await screen.findByText("Sesión de prueba ?hecho=reto")).toBeTruthy();
  });
});

describe("La fila", () => {
  const persona = (id: string) => new RegExp(`^${laFila.personas.find((p) => p.id === id)!.descripcion}`);

  it("numera tocando, quita y renumera, y revisa con el orden correcto", async () => {
    abrir("/jugar/la-fila");
    expect(await screen.findByText(laFila.contexto)).toBeTruthy();
    expect(screen.getByRole("img", { name: /Una fila frente a una ventanilla/ })).toBeTruthy();
    expect(screen.getByText("Imagen generada con IA")).toBeTruthy();
    expect((boton("Revisar") as HTMLButtonElement).disabled).toBe(true);

    fireEvent.click(boton(persona("joven")));
    expect(boton(persona("joven")).getAttribute("aria-pressed")).toBe("true");
    expect(boton(persona("joven")).textContent).toContain("Turno 1.");
    fireEvent.click(boton(persona("gestante")));
    expect(boton(persona("gestante")).textContent).toContain("Turno 2.");
    // Tocar de nuevo al joven le quita el número y la gestante pasa al 1.
    fireEvent.click(boton(persona("joven")));
    expect(boton(persona("joven")).getAttribute("aria-pressed")).toBe("false");
    expect(boton(persona("gestante")).textContent).toContain("Turno 1.");

    for (const id of ["senora", "joven", "perro", "senor"]) fireEvent.click(boton(persona(id)));
    // Con las flechas: el perro de asistencia sube del 4 al 3 (el joven baja al 4) y luego el joven vuelve al 3.
    fireEvent.click(boton(/^Adelantar turno: Un hombre ciego/));
    expect(boton(persona("perro")).textContent).toContain("Turno 3.");
    fireEvent.click(boton(/^Adelantar turno: Un joven/));
    expect(boton(persona("joven")).textContent).toContain("Turno 3.");

    fireEvent.click(boton("Revisar"));
    expect(await screen.findByRole("heading", { name: "Casi… 3 de 5" })).toBeTruthy();
    expect(screen.getAllByText("Atención prioritaria")).toHaveLength(3);
    expect(screen.getAllByText("Turno regular")).toHaveLength(2);
    expect(screen.getByText(/Primero, las personas con atención prioritaria/)).toBeTruthy();
    expect(enviados.at(-1)?.cuerpo).toEqual({ orden: ["gestante", "senora", "joven", "perro", "senor"], momento: null });
  });

  it("«Empezar de nuevo» quita todos los números", async () => {
    abrir("/jugar/la-fila");
    await screen.findByText(laFila.contexto);
    fireEvent.click(boton(persona("joven")));
    fireEvent.click(boton("Empezar de nuevo"));
    expect(boton(persona("joven")).getAttribute("aria-pressed")).toBe("false");
  });
});

describe("Pregunta del Manual", () => {
  const respuestasPregunta = () => enviados.filter((e) => /^\/v1\/preguntas\/.+\/respuesta$/.test(e.ruta));

  it("calentamiento: 3 preguntas, la fallada vuelve al final sin llamar a la API y vuelve a la sesión", async () => {
    abrir("/jugar/pregunta?momento=calentamiento");
    // 1 · Verdadero o falso (falla).
    expect(await screen.findByText(/necesita una persona apoderada/)).toBeTruthy();
    expect(screen.getByText("0 de 3")).toBeTruthy();
    fireEvent.click(boton("Verdadero"));
    expect(await screen.findByText("Casi…")).toBeTruthy();
    expect(screen.getByText("Lo dice el Manual, p. 7, cap. I")).toBeTruthy();
    expect(screen.getByText("1 de 4")).toBeTruthy();
    fireEvent.click(boton("Continuar"));

    // 2 · Chat con frases «…» (acierta).
    const frase = await screen.findByRole("button", { name: /Buenos días. Mi nombre es Andrea Ruiz/ });
    fireEvent.click(frase);
    expect(await screen.findByText("¡Correcto!")).toBeTruthy();
    fireEvent.click(boton("Continuar"));

    // 3 · Caso corto (acierta).
    fireEvent.click(await screen.findByRole("button", { name: /Pides con amabilidad/ }));
    expect(await screen.findByText("¡Correcto!")).toBeTruthy();
    fireEvent.click(boton("Continuar"));

    // Repaso de la 1, calificado en el front.
    expect(await screen.findByText("Repaso: la fallaste antes")).toBeTruthy();
    fireEvent.click(boton("Falso"));
    expect(await screen.findByText("¡Correcto!")).toBeTruthy();
    expect(respuestasPregunta()).toHaveLength(3);
    fireEvent.click(boton("Terminar"));

    expect(await screen.findByText("Sesión de prueba ?hecho=calentamiento")).toBeTruthy();
    expect(enviados.find((e) => e.ruta === "/v1/juegos/pregunta_manual/leccion")?.cuerpo).toEqual({
      preguntas: ["m-derechos-01", "m-presencial-01", "m-turnos-01"],
      momento: "calentamiento",
    });
  });

  it("lección de 5: racha, escena ampliable y resumen con el avance", async () => {
    abrir("/jugar/pregunta");
    fireEvent.click(await screen.findByRole("button", { name: "Falso" }));
    expect(await screen.findByText("¡Correcto!")).toBeTruthy();
    fireEvent.click(boton("Continuar"));
    fireEvent.click(await screen.findByRole("button", { name: /Buenos días. Mi nombre es Andrea Ruiz/ }));
    fireEvent.click(await screen.findByRole("button", { name: "Continuar" }));
    fireEvent.click(await screen.findByRole("button", { name: /Pides con amabilidad/ }));
    expect(await screen.findByText("¡3 seguidas!")).toBeTruthy();
    fireEvent.click(boton("Continuar"));

    // 4 · Escena con imagen: se amplía y Escape la cierra.
    fireEvent.click(await screen.findByRole("button", { name: "Ampliar la imagen" }));
    expect(screen.getByRole("dialog", { name: "Imagen ampliada" })).toBeTruthy();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByText("Imagen generada con IA (Gemini 3.1 Flash Image)")).toBeTruthy();
    fireEvent.click(boton(/A la mujer embarazada, al señor mayor/));
    fireEvent.click(await screen.findByRole("button", { name: "Continuar" }));

    // 5 · Chat con comillas rectas.
    fireEvent.click(await screen.findByRole("button", { name: /Entiendo su molestia/ }));
    expect(await screen.findByText("¡5 seguidas!")).toBeTruthy();
    fireEvent.click(boton("Terminar"));

    expect(await screen.findByRole("heading", { name: "¡Lección perfecta!" })).toBeTruthy();
    expect(screen.getByText("5 de 5", { selector: ".resumen-juego-cifra" })).toBeTruthy();
    expect(await screen.findByText("Manejo de conflicto")).toBeTruthy();
    expect(boton("Jugar otra vez")).toBeTruthy();
    expect(enviados.find((e) => e.ruta === "/v1/juegos/pregunta_manual/leccion")?.cuerpo).toEqual({
      preguntas: ["m-derechos-01", "m-presencial-01", "m-turnos-01", "i-fila-prioritaria", "alterado-p1"],
      momento: null,
    });
  });

  it("la tarjeta de verdadero o falso se desliza: a la derecha es Verdadero", async () => {
    abrir("/jugar/pregunta");
    const tarjeta = await screen.findByTestId("tarjeta-vf");
    fireEvent.pointerDown(tarjeta, { clientX: 100, pointerId: 1 });
    fireEvent.pointerMove(tarjeta, { clientX: 230, pointerId: 1 });
    fireEvent.pointerUp(tarjeta, { clientX: 230, pointerId: 1 });
    expect(await screen.findByText("Casi…")).toBeTruthy();
    expect(respuestasPregunta()[0]?.cuerpo).toEqual({ elegida: 0 });
  });

  it("si la API no tiene preguntas, lo dice y vuelve a /jugar", async () => {
    servidor.use(http.get("*/v1/preguntas/siguiente", () => noEncontrado("No hay preguntas para hoy.")));
    abrir("/jugar/pregunta");
    expect(await screen.findByText("No hay preguntas para hoy.")).toBeTruthy();
    expect(enviados.some((e) => e.ruta.endsWith("/leccion"))).toBe(false);
    fireEvent.click(boton("Volver a jugar"));
    expect(await screen.findByRole("heading", { level: 1, name: "Practicar" })).toBeTruthy();
  });
});

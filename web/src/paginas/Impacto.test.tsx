// @vitest-environment jsdom
import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { manejadoresImpacto } from "../../mocks/impacto";
import { BASE, cuerpoError, montar } from "../admin/pruebas";
import { Impacto } from "./Impacto";

const pedidos: URL[] = [];
const servidor = setupServer(...manejadoresImpacto);
servidor.events.on("request:start", ({ request }) => {
  pedidos.push(new URL(request.url));
});
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
afterEach(() => {
  servidor.resetHandlers();
  pedidos.length = 0;
  cleanup();
  vi.restoreAllMocks();
});
afterAll(() => servidor.close());

async function abrir() {
  montar(<Impacto />, { ruta: "/admin/impacto" });
  await screen.findByRole("heading", { name: "Lo que recupera el método en la simulación" });
}

const tarjeta = (nombre: string) => screen.getByRole("region", { name: nombre });

describe("A3 · Confianza e impacto", () => {
  it("muestra la carga y luego el rótulo grande de la simulación", async () => {
    montar(<Impacto />, { ruta: "/admin/impacto" });
    expect(screen.getByText("Cargando el panel…")).toBeTruthy();
    await screen.findByText("Datos sintéticos de demostración");
    expect(screen.getByRole("note").textContent).toContain(
      "Simulación del diseño con 200 jugadores ficticios: muestra que el método recupera un efecto conocido. No es evidencia de impacto.",
    );
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Confianza e impacto");
    expect(pedidos[0].pathname).toBe("/v1/admin/impacto");
    expect(pedidos[0].search).toBe("");
  });

  it("las tarjetas muestran el ITT, el verdadero y el LATE como secundario", async () => {
    await abrir();
    const prosocialidad = within(tarjeta("Prosocialidad"));
    expect(prosocialidad.getByText("+3,9")).toBeTruthy();
    expect(prosocialidad.getByText("Sube")).toBeTruthy();
    expect(prosocialidad.getByText(/por recibir la invitación · verdadero: \+4,1/)).toBeTruthy();
    expect(prosocialidad.getByText(/^En la simulación, el método recupera un efecto de la invitación de \+3,9/)).toBeTruthy();
    expect(prosocialidad.getByText(/^En quienes practican más por la invitación \(LATE\): \+2,9 puntos/)).toBeTruthy();
    expect(within(tarjeta("Dominio")).getByText(/en el dominio .*el verdadero es \+8,2/)).toBeTruthy();
    const invitacion = within(tarjeta("La invitación a practicar"));
    expect(invitacion.getByText("Quienes recibieron la invitación completaron 13,2 prácticas más hasta la semana 8.")).toBeTruthy();
    const poder = within(tarjeta("Poder estadístico del piloto"));
    expect(poder.getByText(/^Con 200 personas reales, el piloto podría detectar un efecto de la invitación de 0,27/)).toBeTruthy();
    expect(poder.getByRole("columnheader", { name: "N = 1.000" })).toBeTruthy();
  });

  it("tiene el plegable de supuestos y el enlace a los indicadores oficiales", async () => {
    await abrir();
    fireEvent.click(screen.getByText("Supuestos y límites"));
    expect(screen.getByText(/sortearemos por punto de atención/)).toBeTruthy();
    expect(screen.getByText(/Cox \(2004\)/)).toBeTruthy();
    expect(screen.getByText(/En la semana 8 dejó de jugar: 0 % \(0 de 100\) con invitación/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Aprendizaje" }).getAttribute("href")).toBe("/admin/aprendizaje");
  });

  it("grafica la medida elegida por entidad y ronda, con su tabla", async () => {
    await abrir();
    expect(screen.getByRole("heading", { name: "Prosocialidad por entidad y ronda" })).toBeTruthy();
    const barras = screen.getByRole("group", { name: /Prosocialidad por entidad y ronda/ });
    expect(within(barras).getByText("Secretaría de Movilidad")).toBeTruthy();
    expect(within(barras).getAllByText("Todas las entidades")).toHaveLength(1);

    fireEvent.change(screen.getByLabelText("Medida de las gráficas"), { target: { value: "confianza_neta" } });
    expect(screen.getByRole("heading", { name: "Confianza neta por entidad y ronda" })).toBeTruthy();
    const tabla = screen.getByRole("table", { name: /Confianza neta por grupo y ronda/ });
    expect(within(tabla).getByRole("rowheader", { name: "Con invitación" })).toBeTruthy();
  });

  it("las flechas del teclado muestran la ayuda de cada grupo", async () => {
    await abrir();
    const barras = screen.getByRole("group", { name: /Prosocialidad por entidad y ronda/ });
    fireEvent.keyDown(barras, { key: "ArrowDown" });
    const punta = within(barras).getByRole("status");
    expect(punta.hidden).toBe(false);
    expect(punta.textContent).toContain("Todas las entidades");
    expect(punta.textContent).toContain("200 personas");
    fireEvent.keyDown(barras, { key: "Escape" });
    expect(within(barras).getByRole("status", { hidden: true }).hidden).toBe(true);
  });

  it("muestra los gemelos por entidad y por canal, sin personas", async () => {
    await abrir();
    const seccion = screen.getByRole("region", { name: "Grupos gemelos" });
    expect(within(seccion).getByText("Por entidad")).toBeTruthy();
    expect(within(seccion).getAllByText(/Muy parecidos/).length).toBeGreaterThan(0);
    expect(within(seccion).getAllByText("Poco parecidos: no hay un gemelo claro · 6 %").length).toBe(1);
    expect(screen.queryByText(/Jugador sintético/)).toBeNull();
  });

  it("la tabla técnica trae el ITT, el 2SLS (LATE), los verdaderos y la F", async () => {
    await abrir();
    fireEvent.click(screen.getByText("Ver la tabla técnica (ITT, 2SLS y primera etapa)"));
    const tabla = screen.getByRole("table", { name: /ITT \(principal\) y 2SLS/ });
    expect(within(tabla).getAllByRole("row")).toHaveLength(11);
    expect(within(tabla).getByRole("columnheader", { name: "LATE verdadero" })).toBeTruthy();
    expect(within(tabla).getAllByText("0,0388 (EE 0,0142; IC 0,0110 a 0,0666)")).toHaveLength(1);
    expect(within(tabla).getAllByText("28,1")).toHaveLength(2); // F y F robusta de la prosocialidad
  });

  it("al elegir «Solo reales» pide esa fuente y muestra grupos pequeños sin números", async () => {
    await abrir();
    fireEvent.click(screen.getByRole("button", { name: "Solo reales" }));
    await waitFor(() => expect(screen.queryByText("Datos sintéticos de demostración")).toBeNull());
    expect(pedidos.at(-1)?.search).toBe("?fuente=reales");
    expect(screen.getByRole("button", { name: "Solo reales" }).getAttribute("aria-pressed")).toBe("true");
    expect(within(tarjeta("Prosocialidad")).getByText("Sin estimación")).toBeTruthy();
    expect(screen.getAllByText("Grupo pequeño (menos de 10 personas)").length).toBeGreaterThan(0);
    expect(screen.getByText(/Con menos de 10 personas de cada lado del sorteo/)).toBeTruthy();
  });

  it("descarga el CSV de la fuente elegida", async () => {
    const crear = vi.fn(() => "blob:impacto");
    Object.assign(URL, { createObjectURL: crear, revokeObjectURL: vi.fn() });
    const clic = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    await abrir();
    fireEvent.click(screen.getByRole("button", { name: "Descargar CSV" }));
    await waitFor(() => expect(clic).toHaveBeenCalledTimes(1));
    expect(pedidos.at(-1)?.pathname).toBe("/v1/admin/impacto/csv");
    const archivo = (crear.mock.calls[0] as unknown[])[0] as Blob;
    expect(archivo.type).toBe("text/csv;charset=utf-8");
    expect(await archivo.text()).toContain("seccion,grupo,ronda,medida,valor,n,detalle,datos");
  });

  it("si la API falla, ofrece reintentar", async () => {
    servidor.use(
      http.get(`${BASE}/v1/admin/impacto`, () =>
        HttpResponse.json(cuerpoError("SIN_PERMISO", "Solo un admin puede ver este panel."), { status: 403 }),
      ),
    );
    montar(<Impacto />, { ruta: "/admin/impacto" });
    expect(await screen.findByText("No pudimos cargar el panel")).toBeTruthy();
    expect(screen.getByText("Solo un admin puede ver este panel.")).toBeTruthy();
  });
});

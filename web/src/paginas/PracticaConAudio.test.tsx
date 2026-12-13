// @vitest-environment jsdom
import { cleanup, fireEvent, screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, expect, it } from "vitest";
import dominio from "../../../contratos/ejemplos/dominio_dimensiones.json";
import { manejadores } from "../../mocks/manejadores";
import { abrirApp } from "../practica/pruebas-utiles";

const servidor = setupServer(...manejadores);
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
afterEach(() => {
  cleanup();
  servidor.resetHandlers();
});
afterAll(() => servidor.close());

it("pasa de la escena socioemocional a la estratégica y luego a la técnica", async () => {
  abrirApp("/jugar/escucha");
  await screen.findByRole("heading", { name: "La tercera visita" });
  expect(document.querySelector("audio")?.getAttribute("src")).toBe("/escucha/reclamo.mp3");
  expect(screen.getByText(/Don Jorge llega por tercera vez/)).toBeTruthy();

  fireEvent.click(screen.getByRole("button", { name: /^Entiendo su molestia/ }));
  expect(screen.getByText(/Gracias por escucharme/)).toBeTruthy();
  expect(screen.getByRole("heading", { name: "¿Cómo dejas un siguiente paso claro?" })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: /^Si me muestra el número de radicado/ }));
  expect(screen.getByRole("heading", { name: "¡Buena decisión!" })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Siguiente escena" }));
  expect(screen.getByRole("heading", { name: "Antes de cerrar" })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: /^Le prometo/ }));
  expect(screen.getByText(/Pedí permiso en el trabajo para venir/)).toBeTruthy();
  expect(screen.getByRole("heading", { name: "¿Cómo ajustas la expectativa?" })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: /^Reconozco el tiempo/ }));
  fireEvent.click(screen.getByRole("button", { name: "Siguiente escena" }));
  expect(screen.getByRole("heading", { name: "La fila de la ventanilla" })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: /^Aplico la atención preferente/ }));
  fireEvent.click(screen.getByRole("button", { name: /^Le prometo que lo atienden/ }));
  fireEvent.click(screen.getByRole("button", { name: "Ver resultado" }));
  expect(screen.getByText("Acertaste 4 de 6 decisiones.")).toBeTruthy();
});

it("solo habilita imprimir la constancia cuando las tres dimensiones alcanzan la meta", async () => {
  const dimensiones = dominio.dimensiones.map((dimension) => ({
    ...dimension,
    habilidades: dimension.habilidades.map((h, i) => ({
      ...h,
      intentos: i === 0 ? (dimension.id === "estrategica" ? 2 : 3) : 0,
    })),
  }));
  const responder = () => HttpResponse.json({ ...dominio, dimensiones });
  servidor.use(http.get("*/v1/yo/dominio", responder));
  abrirApp("/credenciales");
  expect(await screen.findByText(/obtuviste 2 de las 3 insignias/)).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Imprimir o guardar en PDF" })).toBeNull();

  cleanup();
  const estrategica = dimensiones.find((d) => d.id === "estrategica");
  if (!estrategica) throw new Error("El ejemplo debe incluir la dimensión estratégica.");
  estrategica.habilidades[0].intentos = 3;
  abrirApp("/credenciales");
  expect(await screen.findByRole("button", { name: "Imprimir o guardar en PDF" })).toBeTruthy();
  expect(screen.getByText(/sin acreditación institucional/)).toBeTruthy();
});

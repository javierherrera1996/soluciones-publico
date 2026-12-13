// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import catalogo from "../../public/reels/reels.json";
import { CabeceraPractica } from "../sesion/hoy/CabeceraPractica";
import { ReelDelDia } from "./ReelDelDia";
import { elegirReel, leerCatalogo, pDominioDesde, type Reel } from "./reels";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function servirCatalogo(datos: unknown, ok = true) {
  const f = vi.fn(async () => ({ ok, status: ok ? 200 : 404, json: async () => datos }));
  vi.stubGlobal("fetch", f);
  return f;
}

const reel = (id: string, habilidad: string): Reel => ({
  id,
  titulo: id,
  video: `/reels/${id}.mp4`,
  subtitulos: `/reels/${id}.vtt`,
  poster: null,
  duracion_s: 30,
  dimension: "x",
  habilidad,
  tema: "",
  tema_nombre: "",
  citas: [],
});

describe("ReelDelDia", () => {
  it("cerrado es solo un botón y no carga ni reproduce el video", async () => {
    servirCatalogo(catalogo);
    const { container } = render(<ReelDelDia />);
    expect(await screen.findByRole("button", { name: /Ver el reel del día \(30 s\)/ })).toBeTruthy();
    expect(container.querySelector("video")).toBeNull();
  });

  it("abierto muestra el video con controles, sin autoplay y con subtítulos en español por defecto", async () => {
    servirCatalogo(catalogo);
    const play = vi.spyOn(HTMLMediaElement.prototype, "play").mockImplementation(async () => {});
    const { container } = render(<ReelDelDia />);
    fireEvent.click(await screen.findByRole("button", { name: /Ver el reel del día/ }));
    const video = container.querySelector("video") as HTMLVideoElement;
    expect(video).toBeTruthy();
    expect(video.hasAttribute("controls")).toBe(true);
    expect(video.hasAttribute("autoplay")).toBe(false);
    expect(video.getAttribute("src")).toMatch(/^\/reels\/.+\.mp4$/);
    const pista = container.querySelector("track") as HTMLTrackElement;
    expect(pista.getAttribute("srclang")).toBe("es");
    expect(pista.hasAttribute("default")).toBe(true);
    expect(pista.getAttribute("src")).toMatch(/^\/reels\/.+\.vtt$/);
    expect(play).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Cerrar el reel" }));
    expect(container.querySelector("video")).toBeNull();
    play.mockRestore();
  });

  it("si el catálogo no carga, avisa con amabilidad", async () => {
    servirCatalogo(null, false);
    render(<ReelDelDia />);
    expect((await screen.findByRole("status")).textContent).toMatch(/no está disponible.*Sigue con tu práctica/);
  });

  it("si el video falla, cambia a un aviso amable", async () => {
    servirCatalogo(catalogo);
    vi.spyOn(HTMLMediaElement.prototype, "play").mockImplementation(async () => {});
    const { container } = render(<ReelDelDia />);
    fireEvent.click(await screen.findByRole("button", { name: /Ver el reel del día/ }));
    fireEvent.error(container.querySelector("video") as HTMLVideoElement);
    expect((await screen.findByRole("status")).textContent).toMatch(/no está disponible/);
  });

  it("en el calentamiento aparece en la cabecera y la práctica sigue en pantalla", async () => {
    servirCatalogo(null, false);
    render(
      <MemoryRouter>
        <CabeceraPractica search="?momento=calentamiento&habilidad=manejo_conflicto" />
      </MemoryRouter>,
    );
    expect(await screen.findByRole("status")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Resumen" })).toBeTruthy();
  });

  it("fuera del calentamiento no aparece", () => {
    const f = servirCatalogo(catalogo);
    render(
      <MemoryRouter>
        <CabeceraPractica search="?momento=reto" />
      </MemoryRouter>,
    );
    expect(f).not.toHaveBeenCalled();
  });
});

describe("elección del reel", () => {
  const reels = [reel("a", "atencion_diferencial"), reel("b", "manejo_conflicto"), reel("c", "orientacion_ciudadania")];

  it("con uno solo, ese", () => {
    expect(elegirReel([reels[1]], { atencion_diferencial: 0.1 }, null)?.id).toBe("b");
    expect(elegirReel([], null, null)).toBeNull();
  });

  it("con varios, el de la habilidad más débil", () => {
    expect(elegirReel(reels, { atencion_diferencial: 0.6, manejo_conflicto: 0.2, orientacion_ciudadania: 0.4 }, null)?.id).toBe("b");
  });

  it("sin dominio, el de la habilidad que se practica o el primero", () => {
    expect(elegirReel(reels, null, "orientacion_ciudadania")?.id).toBe("c");
    expect(elegirReel(reels, null, "otra")?.id).toBe("a");
  });

  it("lee el dominio y descarta reels mal formados", () => {
    expect(pDominioDesde({ dimensiones: [{ habilidades: [{ id: "empatia", p_dominio: 0.3 }] }] })).toEqual({ empatia: 0.3 });
    expect(pDominioDesde({})).toBeNull();
    expect(leerCatalogo({ reels: [{ id: "x" }, reels[0]] }).map((r) => r.id)).toEqual(["a"]);
  });

  it("el catálogo publicado trae las etiquetas: dimensión, habilidad, tema y citas", () => {
    const publicados = leerCatalogo(catalogo);
    expect(publicados.length).toBeGreaterThan(0);
    for (const r of publicados) {
      expect(r.dimension).not.toBe("");
      expect(r.tema).not.toBe("");
      expect(r.citas.length).toBeGreaterThan(0);
    }
  });
});

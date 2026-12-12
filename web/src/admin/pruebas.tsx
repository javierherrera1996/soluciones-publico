// Ayudas para las pruebas de A1 y A2: una API falsa con estado (MSW) que filtra y guarda los cambios de rol
// como la API real (api/app/routers/admin.py), y un render con React Query, sesión y router.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router";
import { vi } from "vitest";
import listaUsuarios from "../../../contratos/ejemplos/lista_usuarios.json";
import yoAdmin from "../../../contratos/ejemplos/yo.admin.json";
import { crearClienteApi } from "../lib/api";
import type { CuerpoError, Perfil } from "../lib/tipos";
import { TOKEN_SIMULADO } from "../sesion/fuentes";
import { ContextoSesion, type ValorSesion } from "../sesion/sesion";
import type { CambioRol, ConteoRoles, UsuarioAdmin } from "./tipos";

export const BASE = "https://api.ejemplo.test";
export const ADMIN = yoAdmin.perfil as Perfil;

/** Fecha local "AAAA-MM-DD" de hace `dias` días. */
export function haceDias(dias: number): string {
  const fecha = new Date();
  fecha.setDate(fecha.getDate() - dias);
  const dos = (n: number) => String(n).padStart(2, "0");
  return `${fecha.getFullYear()}-${dos(fecha.getMonth() + 1)}-${dos(fecha.getDate())}`;
}

/** Laura y Marta del ejemplo del contrato, más Andrés. Las fechas son relativas a hoy. */
function personasIniciales(): UsuarioAdmin[] {
  const [laura, marta] = structuredClone(listaUsuarios.usuarios) as UsuarioAdmin[];
  const andres: UsuarioAdmin = {
    perfil: {
      id: "3a7d9c1e-2b4f-4c6d-8e0f-1a2b3c4d5e6f",
      correo: "andres.perez@ejemplo.test",
      nombre: "Andrés Pérez",
      rol: "usuario",
      proveedor: "google",
      es_demo: false,
      entidad: "Secretaría de Hacienda",
    },
    racha: 1,
    ultima_practica: haceDias(1),
  };
  return [{ ...laura, ultima_practica: haceDias(0) }, marta, andres];
}

function contar(personas: UsuarioAdmin[]): ConteoRoles {
  const admin = personas.filter((u) => u.perfil.rol === "admin").length;
  return { todos: personas.length, admin, usuario: personas.length - admin };
}

export function cuerpoError(codigo: CuerpoError["error"]["codigo"], mensaje: string): CuerpoError {
  return { error: { codigo, mensaje, reintentable: false } };
}

/** Estado de la API falsa. `reiniciar()` en cada prueba. */
export const apiFalsa = {
  personas: personasIniciales(),
  /** URLs de cada GET /v1/admin/usuarios. */
  pedidos: [] as URL[],
  /** Cada PATCH: id y cuerpo. */
  cambios: [] as Array<{ id: string; cuerpo: CambioRol }>,
  reiniciar() {
    this.personas = personasIniciales();
    this.pedidos = [];
    this.cambios = [];
  },
};

export const manejadoresAdmin = [
  http.get(`${BASE}/v1/admin/usuarios`, ({ request }) => {
    const url = new URL(request.url);
    apiFalsa.pedidos.push(url);
    const rol = url.searchParams.get("rol");
    const q = (url.searchParams.get("q") ?? "").trim().toLocaleLowerCase("es-CO");
    const usuarios = apiFalsa.personas.filter(
      ({ perfil }) =>
        (!rol || perfil.rol === rol) &&
        (!q || `${perfil.nombre ?? ""} ${perfil.correo}`.toLocaleLowerCase("es-CO").includes(q)),
    );
    // Como la API: el conteo es de todos, sin filtros.
    return HttpResponse.json({ usuarios, conteo: contar(apiFalsa.personas) });
  }),

  http.patch(`${BASE}/v1/admin/usuarios/:id`, async ({ request, params }) => {
    const id = String(params.id);
    const cuerpo = (await request.json()) as CambioRol;
    apiFalsa.cambios.push({ id, cuerpo });
    if (id === ADMIN.id) return HttpResponse.json(cuerpoError("SIN_PERMISO", "No puedes cambiar tu propio rol."), { status: 403 });
    const persona = apiFalsa.personas.find((u) => u.perfil.id === id);
    if (!persona) return HttpResponse.json(cuerpoError("NO_ENCONTRADO", "No encontramos a esa persona."), { status: 404 });
    persona.perfil = { ...persona.perfil, rol: cuerpo.rol };
    if (cuerpo.rol === "admin") persona.racha = null;
    return HttpResponse.json(persona.perfil);
  }),
];

/** Monta `pagina` con un QueryClient nuevo, la sesión de `perfil` y el router en `ruta`. */
export function montar(pagina: ReactNode, { perfil = ADMIN, ruta = "/usuarios" }: { perfil?: Perfil; ruta?: string } = {}) {
  // retryDelay 0: los errores reintentables se reintentan sin esperar.
  const clienteQuery = new QueryClient({ defaultOptions: { queries: { retry: false, retryDelay: 0 } } });
  const api = crearClienteApi({ baseUrl: BASE, obtenerToken: async () => TOKEN_SIMULADO.admin });
  const sesion: ValorSesion = {
    estado: "dentro",
    perfil,
    juego: null,
    error: null,
    api,
    cerrarSesion: vi.fn(async () => {}),
    reintentar: vi.fn(),
  };
  return render(
    <QueryClientProvider client={clienteQuery}>
      <ContextoSesion.Provider value={sesion}>
        <MemoryRouter initialEntries={[ruta]}>{pagina}</MemoryRouter>
      </ContextoSesion.Provider>
    </QueryClientProvider>,
  );
}

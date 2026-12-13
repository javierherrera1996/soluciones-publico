// Registro de la persona y autorización de datos (Ley 1581 de 2012): GET/PUT /v1/yo/registro y
// POST /v1/yo/registro/retirar. Tipos iguales a contratos/schemas/registro*.schema.json.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useSesion } from "../sesion/sesion";
import type { Canal } from "./almacen";

export type TextoAutorizacion = { version: string; responsable: string; resumen: string; completo: string };

/** registro.schema.json */
export type Registro = {
  nombre: string | null;
  correo: string;
  entidad: string | null;
  canal: Canal | null;
  autoriza: boolean;
  version_texto: string | null;
  /** Fecha ISO de la última respuesta (autorizó o retiró); null si nunca respondió. */
  autorizado_en: string | null;
  registro_completo: boolean;
  texto: TextoAutorizacion;
  entidades: string[];
};

/** registro_entrada.schema.json */
export type RegistroEntrada = {
  nombre: string;
  entidad: string | null;
  canal: Canal | null;
  autoriza: boolean;
  version_texto?: string | null;
};

export const CLAVE_REGISTRO = ["registro"] as const;
export const NOMBRE_MIN = 2;
export const NOMBRE_MAX = 80;

/** Lo mismo que valida la API: de 2 a 80 caracteres, sin correos ni números. null = está bien. */
export function problemaNombre(nombre: string): string | null {
  const limpio = nombre.trim();
  if (limpio.length < NOMBRE_MIN) return "Escribe tu nombre (mínimo 2 letras).";
  if (limpio.length > NOMBRE_MAX) return "El nombre puede tener hasta 80 caracteres.";
  if (/@|\d/.test(limpio)) return "El nombre no lleva correos ni números de documento.";
  return null;
}

export function useRegistro() {
  const { api, perfil } = useSesion();
  return useQuery({
    queryKey: [...CLAVE_REGISTRO, perfil?.id],
    queryFn: () => api.get<Registro>("/v1/yo/registro"),
    enabled: perfil?.rol === "usuario",
    retry: false,
    staleTime: 60_000,
  });
}

function useCambioRegistro<V>(pedir: (v: V) => Promise<Registro>) {
  const { perfil } = useSesion();
  const clienteQuery = useQueryClient();
  return useMutation<Registro, Error, V>({
    mutationFn: pedir,
    onSuccess: (registro) => clienteQuery.setQueryData([...CLAVE_REGISTRO, perfil?.id], registro),
  });
}

export function useGuardarRegistro() {
  const { api } = useSesion();
  return useCambioRegistro((entrada: RegistroEntrada) => api.put<Registro>("/v1/yo/registro", entrada));
}

export function useRetirarAutorizacion() {
  const { api } = useSesion();
  return useCambioRegistro((_: void) => api.post<Registro>("/v1/yo/registro/retirar"));
}

export const fechaLarga = (iso: string) =>
  new Date(iso).toLocaleDateString("es-CO", { day: "numeric", month: "long", year: "numeric" });

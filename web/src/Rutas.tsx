import { Route, Routes } from "react-router";
import { Marco } from "./componentes/Marco";
import { Conversacion } from "./conversacion/Conversacion";
import { Casos } from "./paginas/Casos";
import { Confianza } from "./paginas/Confianza";
import { ConfianzaResultados } from "./paginas/ConfianzaResultados";
import { Credenciales } from "./paginas/Credenciales";
import { Documentos } from "./paginas/Documentos";
import { Impacto } from "./paginas/Impacto";
import { Ingresar } from "./paginas/Ingresar";
import { JugarEscucha } from "./paginas/JugarEscucha";
import { JugarInicio } from "./paginas/JugarInicio";
import { JugarLaFila } from "./paginas/JugarLaFila";
import { JugarPregunta } from "./paginas/JugarPregunta";
import { JugarQueLeFalto } from "./paginas/JugarQueLeFalto";
import { JugarTermometro } from "./paginas/JugarTermometro";
import { Inicio } from "./paginas/Inicio";
import { JugarSede } from "./sede/LaSede";
import { Aprendizaje } from "./paginas/Aprendizaje";
import { Liga } from "./paginas/Liga";
import { Panel } from "./paginas/Panel";
import { Pausa } from "./paginas/Pausa";
import { Perfil } from "./paginas/Perfil";
import { Preguntas } from "./paginas/Preguntas";
import { Progreso } from "./paginas/Progreso";
import { Sesion } from "./paginas/Sesion";
import { Usuarios } from "./paginas/Usuarios";
import { GuardaInvitado, GuardaRol, RedireccionInicial } from "./sesion/guardas";
import { Traducelo } from "./traducelo/Traducelo";
import { Chat } from "./paginas/Chat";
import { PuertaBienvenida } from "./onboarding/PuertaBienvenida";

/** Rutas por rol (SPEC §14 y §15). Un usuario que abre /panel vuelve a /sesion; un admin que abre /inicio, a /panel. */
export function Rutas() {
  return (
    <Routes>
      <Route path="/" element={<RedireccionInicial />} />
      <Route element={<GuardaInvitado />}>
        <Route path="/ingresar" element={<Ingresar />} />
      </Route>
      <Route element={<GuardaRol rol="usuario" />}>
        {/* Bienvenida de la primera vez (onboarding/): va antes de cualquier pantalla del usuario. */}
        <Route element={<PuertaBienvenida />}>
        <Route element={<Marco />}>
          <Route path="/sesion" element={<Sesion />} />
          <Route path="/progreso" element={<Progreso />} />
          <Route path="/inicio" element={<Inicio />} />
          <Route path="/liga" element={<Liga />} />
          <Route path="/perfil" element={<Perfil />} />
          <Route path="/credenciales" element={<Credenciales />} />
          <Route path="/confianza" element={<Confianza />} />
          <Route path="/confianza/resultados" element={<ConfianzaResultados />} />
          <Route path="/jugar/conversacion" element={<Conversacion />} />
          <Route path="/jugar/traducelo" element={<Traducelo />} />
          <Route path="/jugar" element={<JugarInicio />} />
          <Route path="/jugar/escucha" element={<JugarEscucha />} />
          <Route path="/jugar/pregunta" element={<JugarPregunta />} />
          <Route path="/jugar/que-le-falto" element={<JugarQueLeFalto />} />
          <Route path="/jugar/termometro" element={<JugarTermometro />} />
          <Route path="/jugar/la-fila" element={<JugarLaFila />} />
          <Route path="/jugar/la-sede" element={<JugarSede />} />
          <Route path="/pausa" element={<Pausa />} />
          <Route path="/chat" element={<Chat />} />
        </Route>
        </Route>
      </Route>
      <Route element={<GuardaRol rol="admin" />}>
        <Route element={<Marco />}>
          <Route path="/panel" element={<Panel />} />
          <Route path="/usuarios" element={<Usuarios />} />
          <Route path="/casos" element={<Casos />} />
          <Route path="/documentos" element={<Documentos />} />
          <Route path="/preguntas" element={<Preguntas />} />
          <Route path="/admin/impacto" element={<Impacto />} />
          <Route path="/admin/aprendizaje" element={<Aprendizaje />} />
        </Route>
      </Route>
      <Route path="*" element={<RedireccionInicial />} />
    </Routes>
  );
}

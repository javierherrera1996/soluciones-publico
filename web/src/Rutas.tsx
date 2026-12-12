import { Route, Routes } from "react-router";
import { Marco } from "./componentes/Marco";
import { Casos } from "./paginas/Casos";
import { Ingresar } from "./paginas/Ingresar";
import { Inicio } from "./paginas/Inicio";
import { Liga } from "./paginas/Liga";
import { Panel } from "./paginas/Panel";
import { Perfil } from "./paginas/Perfil";
import { Usuarios } from "./paginas/Usuarios";
import { GuardaInvitado, GuardaRol, RedireccionInicial } from "./sesion/guardas";

/** Rutas por rol (SPEC §14 y §15). Un usuario que abre /panel vuelve a /inicio y viceversa. */
export function Rutas() {
  return (
    <Routes>
      <Route path="/" element={<RedireccionInicial />} />
      <Route element={<GuardaInvitado />}>
        <Route path="/ingresar" element={<Ingresar />} />
      </Route>
      <Route element={<GuardaRol rol="usuario" />}>
        <Route element={<Marco />}>
          <Route path="/inicio" element={<Inicio />} />
          <Route path="/liga" element={<Liga />} />
          <Route path="/perfil" element={<Perfil />} />
        </Route>
      </Route>
      <Route element={<GuardaRol rol="admin" />}>
        <Route element={<Marco />}>
          <Route path="/panel" element={<Panel />} />
          <Route path="/usuarios" element={<Usuarios />} />
          <Route path="/casos" element={<Casos />} />
        </Route>
      </Route>
      <Route path="*" element={<RedireccionInicial />} />
    </Routes>
  );
}

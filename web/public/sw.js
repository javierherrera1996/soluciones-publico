// Service worker de Cuidadores Play (HAC-26 y HAC-40): muestra los avisos push y abre la app al tocarlos.
// No guarda nada en caché ni intercepta pedidos: la app siempre pide sus datos a la API.
// main.tsx no lo registra con VITE_USE_MOCKS=true, porque MSW usa su propio service worker en el mismo alcance.

const TITULO_POR_DEFECTO = "Cuidadores Play";
const ICONO = "/iconos/icono-192.png";
const MENSAJE_AVISO_NUEVO = "cuidadores-play:aviso-nuevo"; // igual que en src/notificaciones/consultas.ts

self.addEventListener("install", () => {
  self.skipWaiting();
});

self.addEventListener("activate", (evento) => {
  evento.waitUntil(self.clients.claim());
});

/** Solo rutas internas de la app («/inicio»); cualquier otra cosa abre el inicio. */
function rutaSegura(url) {
  return typeof url === "string" && /^\/(?![/\\])/.test(url) ? url : "/";
}

/** El aviso que manda la API: {id, tipo, titulo, cuerpo, url}. Si no llega en JSON, el texto va como cuerpo. */
function leerAviso(datos) {
  if (!datos) return {};
  try {
    const aviso = datos.json();
    return aviso && typeof aviso === "object" ? aviso : {};
  } catch {
    return { cuerpo: datos.text() };
  }
}

self.addEventListener("push", (evento) => {
  const aviso = leerAviso(evento.data);
  const titulo = typeof aviso.titulo === "string" && aviso.titulo ? aviso.titulo : TITULO_POR_DEFECTO;
  const opciones = {
    body: typeof aviso.cuerpo === "string" ? aviso.cuerpo : "",
    icon: ICONO,
    badge: ICONO,
    lang: "es-CO",
    // Un recordatorio nuevo reemplaza al anterior del mismo tipo en vez de apilarse.
    tag: typeof aviso.tipo === "string" ? aviso.tipo : "aviso",
    renotify: true,
    data: { url: rutaSegura(aviso.url) },
  };
  evento.waitUntil(
    Promise.all([
      self.registration.showNotification(titulo, opciones),
      // Las pestañas abiertas refrescan la campana.
      self.clients
        .matchAll({ type: "window", includeUncontrolled: true })
        .then((pestanas) => pestanas.forEach((p) => p.postMessage({ tipo: MENSAJE_AVISO_NUEVO }))),
    ]),
  );
});

self.addEventListener("notificationclick", (evento) => {
  evento.notification.close();
  const destino = new URL(rutaSegura(evento.notification.data && evento.notification.data.url), self.location.origin).href;
  evento.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then(async (pestanas) => {
      const abierta = pestanas.find((p) => new URL(p.url).origin === self.location.origin);
      if (abierta) {
        await abierta.focus();
        if (abierta.url !== destino && "navigate" in abierta) {
          try {
            await abierta.navigate(destino);
          } catch {
            // Una pestaña que este service worker no controla no se puede llevar a otra ruta: queda enfocada.
          }
        }
        return;
      }
      await self.clients.openWindow(destino);
    }),
  );
});

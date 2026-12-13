# Cuidadores Play

**Equipo Soluciones · Hackathon GovTech 2026 · Reto Empleabilidad de la Secretaría General de la Alcaldía Mayor de Bogotá**

Cuidadores Play convierte la formación en atención ciudadana de la estrategia *Cuidadores de la Confianza* en una práctica diaria de 5 minutos, con tono de juego. Cada día el servidor público ve un reel corto, atiende a un ciudadano simulado por IA y recibe retroalimentación por criterio; un motor adaptativo elige el siguiente reto según lo que esa persona domina, y unos juegos de economía del comportamiento miden la confianza.

| Documento | Para qué sirve |
| --- | --- |
| [docs/PRD.md](docs/PRD.md) | **Qué** construimos y **por qué**: problema, usuarios, requisitos, juegos, viabilidad y riesgos |
| [docs/SPEC.md](docs/SPEC.md) | **Cómo** lo construimos: estructura, API, base de datos, algoritmos, agentes y despliegue |
| [AGENTS.md](AGENTS.md) | Reglas que lee cualquier agente de código antes de tocar el repositorio |
| [Presentación](https://claude.ai/artifact/QDSMytFygzUTYP3LLsRZ7e) | Del problema al producto, para el jurado |
| [Boceto en Figma](https://www.figma.com/design/a1O1v2WufF0j3bmauVz9VK) | Todas las pantallas del MVP, usuario y admin, en celular y computador; las reglas y los enlaces a cada marco están en [SPEC §15](docs/SPEC.md) |

---

## Cómo vamos a construirlo

Trabajamos con **Scrum** y construimos el producto **por capas**: primero algo pequeño que funcione de punta a punta y esté desplegado, y en cada sprint le agregamos una capa nueva. Cada sprint termina con un **MVP desplegado** que se puede usar y mostrar. Si el tiempo se acaba, presentamos el último MVP terminado.

```
Sprint 1 ── Base desplegada ── front + back + base de datos, sin IA
Sprint 2 ── Front de juego ─── se ve y se siente como un juego
Sprint 3 ── Datos ──────────── la app aprende de cada persona
Sprint 4 ── Modelos ────────── la IA conversa y califica
Sprint 5 ── Juegos ─────────── sesión variada y medición de la confianza
Sprint 6 ── Videos ─────────── el reel del día, y la demo congelada
```

Se entra con **Google o Microsoft** (Supabase Auth) y hay dos roles: **usuario**, el servidor que practica, y **admin**, la Secretaría General, que ve el panel y gestiona personas y casos. Todo se ve en el celular y en el computador.

**Stack de hoy:**

- **App:** front en React + Vite y API en FastAPI (Python 3.12), desplegados como dos proyectos de Vercel (plan Pro); solo `main` despliega.
- **Datos e ingreso:** Supabase, con Postgres (migraciones de Alembic hasta la 0014), ingreso con Google y Microsoft y tareas programadas con `pg_cron` y `pg_net`.
- **IA:** Claude por la API de Anthropic, `claude-haiku-5-5` y `claude-sonnet-5-5`, con tope de gasto diario en `uso_ia`.
- **Archivos y avisos:** los reels, la voz y los efectos son archivos estáticos pregenerados. Los avisos son web push con VAPID.

**Azure:** es la arquitectura que proponemos para la Alcaldía, documentada pero no desplegada. Usa Static Web Apps, Container Apps, PostgreSQL Flexible, Entra ID, Blob con Front Door y Claude en Foundry, y costaría entre USD 0,54 y 0,73 por servidor al mes. El diagrama, la migración y los costos están en el [PRD, «Arquitectura en Azure»](docs/PRD.md#arquitectura-en-azure). La API ya está en Docker (`api/Dockerfile`) y toda la configuración entra por variables de entorno.

### El equipo

| Persona | Rol en Scrum | Parte del sistema | Carpeta |
| --- | --- | --- | --- |
| Javier | Product Owner | Back, despliegue y agentes de IA | `api/`, despliegue |
| Persona 1 · [__] | Desarrollo | Base de datos, motor adaptativo y simulación | `api/app/db`, `api/app/motor` |
| Persona 3 · [__] | Desarrollo | Front: app y panel | `web/` |
| Persona 4 · [__] | Desarrollo | Contenido, reels, video y pitch | `contenido/`, `reels/` |
| [__] | Scrum Master (puede rotar) | Cuida el tiempo, los eventos y los bloqueos | — |

Cada persona dirige de 2 a 3 agentes de código en paralelo, uno por issue y cada uno en su propio *worktree* de git (ver [AGENTS.md](AGENTS.md)).

### Los eventos de Scrum en la hackathon

| Evento | Cuándo | Duración |
| --- | --- | --- |
| Planeación del sprint | Al empezar cada sprint | 10 min: objetivo y quién hace qué |
| Daily | Cada hora | 5 min de pie: qué hice, qué sigue, qué me bloquea |
| Revisión del sprint | Al cerrar el sprint | 10 min: demo del MVP desplegado; el Product Owner lo acepta o no |
| Retrospectiva | Después de la revisión | 5 min: una cosa que mejorar |

**Definición de terminado** (para cualquier issue): está en `main` por un pull request revisado por otra persona, sus pruebas pasan, está desplegado, funciona en un celular, no tiene claves ni datos reales en el código y se puede mostrar en la revisión.

Las ideas nuevas **no entran al sprint en curso**: van al backlog en Linear con su criterio de aceptación, y el Product Owner decide en qué sprint entran.

---

## Los sprints, uno por uno

Horarios de Bogotá; suponemos que la entrega cierra el domingo a las 9:50 a. m. El trabajo de los sprints siguientes empieza antes, en ramas aparte: por ejemplo, los agentes de IA se construyen desde el sábado aunque entren al producto en el sprint 4. Así nadie espera.

### Sprint 1 · Base desplegada · sábado 2:00 a 5:00 p. m.

**Objetivo:** front, back y base de datos funcionando juntos en una URL pública, sin costo y sin IA.

**Qué puede hacer la persona usuaria:** entra con Google o Microsoft (o con una cuenta demo), ve su racha, abre un caso escrito ("Llevo dos horas esperando y nadie me dice qué papel me falta"), responde por texto, ve una respuesta modelo, se autoevalúa con los cuatro criterios de la rúbrica (empatía, claridad, solución, plazo) y su racha sube. Un admin entra, ve la lista de personas con su rol y puede cambiarlo.

**Cómo trabajamos en paralelo:**

1. **Los primeros 30 minutos, los cuatro juntos**, dejamos en `contratos/` las rutas de la API, los formatos JSON y las tablas (punto de partida: [SPEC §4 a §6](docs/SPEC.md)).
2. **Después, cada quien por su lado, sin esperar a nadie:**

| Quién | Qué hace | Mientras tanto trabaja contra |
| --- | --- | --- |
| Javier | Repositorio, FastAPI con `/salud`, `/v1/yo`, `/v1/casos/siguiente`, `/v1/respuestas`, `/v1/juego` y `/v1/admin/usuarios`; verificación del token de Supabase y del rol; ingreso con Google y Microsoft; cuentas demo; API y front en Vercel; GitHub Actions | — |
| Front | Ingreso, rutas por rol, diseño responsivo (celular y computador) y pantallas de inicio, caso, respuesta modelo, autoevaluación y lista de usuarios del admin | Un servidor falso (MSW) que responde con `contratos/ejemplos/` |
| Base de datos | Esquema, migraciones con Alembic, datos semilla y `pgvector` en Supabase; tabla `perfiles` con el rol, disparador que la llena al primer ingreso y RLS en todas las tablas | Su propio proyecto de Supabase |
| Contenido | 5 casos con respuesta modelo y la rúbrica con anclas de 0, 0,5 y 1 | El formato JSON de `contratos/` |

3. **A las 4:30 p. m. se conecta todo:** el front apunta a la API real y la API a Supabase.

**Terminado cuando:** desde la URL pública alguien entra con Google (Microsoft pasó al sprint 2), completa un caso, su autoevaluación queda guardada en Supabase y la racha sube a 1; un admin ve la lista de personas y cambia un rol.
**Si se atrasa:** el front se publica con datos falsos y la API se conecta al empezar el sprint 2; si Google ya funciona, Microsoft puede entrar al empezar el sprint 2.

### Sprint 2 · Front de juego · sábado 5:00 a 8:00 p. m.

**Objetivo:** que la misma práctica se vea y se sienta como un juego.

- **Front:** pantallas con el diseño del boceto de Figma (Nunito, colores vivos, tarjetas con relieve), animaciones de racha y XP, app instalable en el celular (PWA).
- **Datos:** XP, meta diaria y liga semanal con datos de ejemplo.
- **Contenido:** 10 casos en total; empieza el contenido de los juegos y la plantilla de reel.
- **Javier:** revisión e integración continua; ingreso con Microsoft (pasó del sprint 1); en su rama, el ciudadano simulado y el evaluador.

**Terminado cuando:** la app se instala en el celular, se ve como el boceto y la racha y el XP se animan al terminar un caso.

### Sprint 3 · Datos · sábado 8:00 a 11:00 p. m.

**Objetivo:** que la app aprenda de cada persona con los datos que ya genera, y que la Alcaldía los vea.

- **Datos:** motor adaptativo (BKT para el dominio, Elo para la dificultad y selección del caso con probabilidad de acierto cercana a 0,7), alimentado por la autoevaluación; simulador de servidores sintéticos y gráfica *adaptativo contra orden fijo*.
- **Front:** panel básico con práctica semanal y dominio por habilidad.
- **Sesión diaria y tres dimensiones** (migración 0009, [SPEC §8.5 y §8.6](docs/SPEC.md)): las preguntas se ordenan en diez habilidades y tres dimensiones (técnicas, socioemocionales y estratégicas); el usuario entra a `/sesion` (calentamiento, reto y bonus elegidos por la dimensión más débil y LinUCB) y ve su avance en `/progreso`.
- **Javier:** carga del contenido a `pgvector`.
- **Contenido:** jugadores sintéticos, textos de consentimiento y 10 respuestas calificadas a mano para probar al evaluador.
- **Banco de preguntas y avisos** (contratos y migración 0005 ya en `contratos/` y [SPEC §4 y §5.1](docs/SPEC.md)): preguntas con su fuente (las de los cursos de ejemplo, las que escribe el admin y las que la IA propone desde un documento, que siempre aprueba una persona), el motor alimentado también por esas respuestas, y notificaciones en la app y push.

**Terminado cuando:** después de dos casos, el tercero cambia según el dominio; el panel muestra datos; la gráfica compara el motor con un orden fijo.

> Si para el jurado pesa más ver la IA temprano, los sprints 3 y 4 se pueden intercambiar.

### Sprint 4 · Modelos · sábado 11:00 p. m. a domingo 2:00 a. m.

**Objetivo:** que la IA haga lo que hasta ahora hacía la persona: conversar como ciudadano y calificar.

- **Javier:** ciudadano simulado (Claude Haiku) y evaluador con tres lecturas (Claude Sonnet), con reintentos y respuestas de respaldo.
- **Datos:** el motor usa la calificación de la IA en lugar de la autoevaluación; selector LinUCB.
- **Front:** chat con el ciudadano y retroalimentación por criterio.
- **Contenido:** prueba del evaluador contra las 10 respuestas calificadas a mano.

**Terminado cuando:** una persona conversa hasta 6 turnos, recibe su calificación en menos de 10 segundos y su dominio se actualiza con ella.
**Si se atrasa:** el evaluador lee una sola vez; si falla, vuelve la autoevaluación.

### Sprint 5 · Juegos · domingo 2:00 a 5:00 a. m.

**Objetivo:** una sesión variada y la medición de la confianza.

- **Front:** sesión de calentamiento, reto y bonus; juegos *¿Qué le faltó?* y *Termómetro del ciudadano*; pantallas de los juegos de confianza (dictador, ultimátum y confianza).
- **Javier:** juego *Tradúcelo claro* (usa el evaluador), índices de confianza por entidad, pop-up aleatorio y cálculo 2SLS sobre los jugadores sintéticos (D17).
- **Datos:** lógica de los juegos de confianza y formato del juego en LinUCB.
- **Contenido:** contenido final de los juegos.

**Terminado cuando:** una sesión tiene calentamiento, reto y bonus, y el panel muestra los índices de confianza y el efecto estimado de practicar (2SLS), con los jugadores sintéticos.

### Sprint 6 · Videos · domingo 5:00 a 7:00 a. m.

**Objetivo:** el reel del día antes del reto, y la demo congelada.

- **Contenido:** reels hechos a mano con voz de ElevenLabs, servidos como archivos estáticos del front (`web/public/reels`).
- **Javier:** guionista y verificador para generar reels desde el contenido oficial, con cada frase citada.
- **Front:** reproductor del reel en la pantalla de inicio.
- **Datos:** prueba del flujo completo, respuestas de respaldo y etiqueta `sprint6` en la rama `demo`.

**Terminado cuando:** a las 7:00 a. m. la demo corre completa dos veces seguidas y queda congelada.

### Entrega · domingo 7:00 a 9:30 a. m.

Video de 2 minutos, pitch y entrega en la plataforma. Media hora antes de presentar, alguien abre la app para despertar el servidor gratuito.

### Después de la hackathon: sprints de 2 semanas

| Sprint | Objetivo |
| --- | --- |
| 7 · Migración a Azure | El mismo código en la arquitectura de Azure de la Alcaldía (Bicep y azd), con el tenant de Entra ID de la Alcaldía y Claude en Microsoft Foundry |
| 8 · Lista para piloto | Autorización de datos, material oficial y evaluador calibrado con unas 100 respuestas |
| 9 a 10 · Piloto cerrado | Una entidad, unos 50 servidores y línea base de confianza |
| 11 a 13 · Piloto ampliado | 500 servidores, confianza en las semanas 4 y 8 e informe del piloto |

---

## Qué agrega cada sprint, capa por capa

| Capa | 1 · Base | 2 · Front | 3 · Datos | 4 · Modelos | 5 · Juegos | 6 · Videos |
| --- | --- | --- | --- | --- | --- | --- |
| Front | Pantallas simples | Diseño de Figma, animaciones, PWA | Panel básico | Chat y retroalimentación | Juegos, liga y confianza | Reproductor del reel |
| Back | Casos, respuestas y racha | XP y meta diaria | Motor adaptativo y eventos | Sesiones con IA y respaldo | Lógica de juegos y confianza | Generación de reels |
| Datos | Tablas mínimas y 5 casos | 10 casos | Dominio y jugadores sintéticos | Calificaciones con evidencia | Resultados de juego y confianza | Contenido en pgvector y reels |
| IA | — | — | — (solo algoritmos) | Ciudadano y evaluador | *Tradúcelo claro* | Guionista y verificador |
| Calificación | Autoevaluación | Igual | Igual, alimenta al motor | Evaluador de IA | Igual | Igual |
| Despliegue | Vercel y Supabase (con ingreso) | Igual | Igual | + clave de Claude | Igual | + reels estáticos en el front |

---

## Arrancar en local

```bash
# base de datos local
docker compose up -d db

# back
cd api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt   # dependencias y pytest
cp .env.example .env            # DATABASE_URL, SUPABASE_URL, SUPABASE_ANON_KEY y DEMO_*
alembic upgrade head            # cuando existan las migraciones (HAC-4)
uvicorn app.main:app --reload   # http://localhost:8000/salud

# front
cd web
npm install
cp .env.example .env            # VITE_API_URL, VITE_SUPABASE_URL, VITE_SUPABASE_ANON_KEY o VITE_USE_MOCKS=true
npm run dev                     # http://localhost:5173
```

Despliegue gratis paso a paso: [SPEC §12](docs/SPEC.md).

## Cómo contribuir

1. Toma un issue de Linear del sprint en curso y crea la rama `cp-<n>-<descripcion>`.
2. Lee [AGENTS.md](AGENTS.md) y [docs/SPEC.md](docs/SPEC.md); si vas a cambiar `contratos/`, avísalo en el grupo.
3. Abre un pull request pequeño, con pruebas y CI en verde, y pide revisión a otra persona.
4. Al cerrar cada sprint, el Product Owner etiqueta `main` como `sprintN`.

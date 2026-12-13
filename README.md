<p align="center">
  <img src="web/public/marca/logo-confia-256.png" alt="Logo de ConfiApp" width="170" height="128">
</p>

<h1 align="center">ConfiApp</h1>

<p align="center">
  <strong>La confianza se practica.</strong><br>
  Cinco minutos al día para que lo que se aprende en <em>Cuidadores de la Confianza</em> llegue a cada ventanilla de Bogotá.
</p>

<p align="center">
  <a href="https://cuidadores-play.vercel.app"><img alt="App en producción" src="https://img.shields.io/badge/app-en%20producci%C3%B3n-2A7FD6"></a>
  <a href="LICENSE"><img alt="Licencia MIT" src="https://img.shields.io/badge/licencia-MIT-011C6B"></a>
  <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-011C6B">
  <img alt="React 19" src="https://img.shields.io/badge/React-19-011C6B">
</p>

<p align="center">
  <a href="https://cuidadores-play.vercel.app"><strong>Probar la app</strong></a> ·
  <a href="presentacion/ConfiApp-presentacion.pdf">Presentación</a> ·
  <a href="docs/PRD.md">PRD</a> ·
  <a href="docs/SPEC.md">Especificación técnica</a>
</p>

<p align="center"><sub>Equipo Soluciones · Hackathon GovTech 2026 · Reto Empleabilidad de la Secretaría General de la Alcaldía Mayor de Bogotá</sub></p>

---

## Contenido

- [Resumen](#resumen)
- [El problema](#el-problema)
- [La solución](#la-solución)
- [Funcionalidades](#funcionalidades)
- [Motor adaptativo](#motor-adaptativo)
- [Evaluación de impacto](#evaluación-de-impacto)
- [Arquitectura](#arquitectura)
- [Privacidad y ética](#privacidad-y-ética)
- [Calidad](#calidad)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Arrancar en local](#arrancar-en-local)
- [Estado y próximos pasos](#estado-y-próximos-pasos)
- [Documentación](#documentación)
- [Equipo](#equipo)
- [Cómo contribuir](#cómo-contribuir)
- [Licencia](#licencia)

## Resumen

ConfiApp convierte la formación en atención ciudadana de la estrategia distrital *Cuidadores de la Confianza* en una práctica diaria de cinco minutos, con tono de juego. Cada día, el servidor público hace un calentamiento, un reto y un bonus basados en el *Manual de Servicio a la Ciudadanía*. Un motor adaptativo elige el siguiente reto según lo que esa persona domina. La IA hace de ciudadano simulado y da retroalimentación por criterio. La Secretaría General ve el avance en agregado, con los cuatro indicadores oficiales del reto.

La práctica **no evalúa el desempeño de nadie**: es para aprender.

**Pruébala:** entra a [cuidadores-play.vercel.app](https://cuidadores-play.vercel.app) y toca «Probar como usuario» para jugar sin cuenta. El panel de la Secretaría está en el enlace «Ver panel de administración (demo)». Todos los datos de las cuentas de prueba son ficticios.

## El problema

*Cuidadores de la Confianza* ya funciona. Forma a servidores y contratistas del Distrito en tres capacidades: **técnicas** (protocolos, atención diferencial, peticiones y lenguaje claro), **socioemocionales** y **estratégicas**. Ya hay más de 7.000 servidores formados (Alcaldía de Bogotá, noviembre de 2025), pero el modelo tiene tres límites:

- **Escala.** El crecimiento depende de un equipo central de seis personas.
- **Continuidad.** Entre sesiones no hay práctica ni refuerzo, y menos del 30 % de lo que se aprende en una capacitación llega al puesto de trabajo (ATD).
- **Autonomía.** Las entidades y los funcionarios no pueden autogestionar lo aprendido.

> **Pregunta del reto:** ¿cómo diseñar una herramienta que acompañe a los servidores públicos en su día a día, fortaleciendo sus habilidades técnicas, socioemocionales y estratégicas, para mejorar la calidad del servicio a la ciudadanía?

## La solución

Un gimnasio diario para la atención ciudadana: **juega** cinco minutos, **aprende** con un motor que se adapta a cada persona y **muestra** el cambio a la Secretaría.

| Momento | Duración | Qué pasa |
| --- | --- | --- |
| Calentamiento | 1 min | Un juego rápido, sin escribir: *Pregunta del Manual*, *¿Qué le faltó?* o *La fila* |
| Reto | 3 min | Decidir con el *Termómetro del ciudadano*, o producir: conversación con un ciudadano simulado por IA o *Tradúcelo claro* |
| Bonus | opcional | Un juego más, con XP doble, en otra dimensión |

Si la persona necesita reforzar el autocuidado, la sesión sugiere una **pausa activa** guiada. Con el día terminado, Hoy ofrece tres extras opcionales del mismo peso: un caso con la IA, *Escucha y decide* y el juego de confianza.

## Funcionalidades

### Para el servidor público

- **Ingreso sin fricción:** con Google, con correo y contraseña (y confirmación por correo), o sin cuenta con «Probar como usuario». El ingreso con Microsoft queda listo para activarse con la cuenta institucional.
- **Registro con autorización de datos** (Ley 1581 de 2012). El texto está versionado: si cambia, la persona vuelve a autorizar. Cada autorización y cada retiro quedan como constancia. Al registrarse llega un correo de bienvenida.
- **Juegos basados en el Manual:** *Pregunta del Manual*, *¿Qué le faltó?*, *La fila*, *Termómetro del ciudadano*, *Conversación con el ciudadano*, en la que el ánimo del ciudadano cambia según cómo le respondas, y *Tradúcelo claro*, que pasa un texto a lenguaje claro.
- ***Escucha y decide*:** llamadas con audio en las que se elige cómo seguir la atención, con transcripción accesible.
- **Retroalimentación por criterio,** con evidencia: lo que hiciste bien, lo que faltó y cómo mejorarlo.
- **Pregúntale a la IA:** el servidor plantea una situación y recibe pasos concretos con **citas del Manual verificadas al pie de la letra**. Las conversaciones no se guardan.
- **Hábito:** XP y niveles, racha con bonus diario, meta del día, insignias por dimensión, liga semanal, *Mis credenciales*, reels de 30 segundos y sonidos de juego.
- **Accesible:** funciona en celular y computador, se instala como app (PWA), admite notificaciones web, modo claro y oscuro, contraste AA, tipografía Atkinson Hyperlegible y la preferencia de reducir movimiento.

### Para la Secretaría General

- **Panel de aprendizaje** con los cuatro indicadores oficiales del reto: uso activo mensual, recordación a tres meses, cuidadores recurrentes y satisfacción laboral. Se exportan a CSV.
- **Panel de impacto** con el diseño experimental, el resultado principal (ITT), el efecto en quienes practican (LATE) y el poder estadístico.
- **Gestión de contenido:** personas, casos y preguntas. Toda pregunta generada con IA necesita aprobación humana antes de publicarse.
- **Control del gasto en IA:** un medidor del gasto del día frente al tope diario.

Mientras no haya piloto, los paneles muestran **datos sintéticos de demostración, rotulados como tales**.

## Motor adaptativo

| Pieza | Pregunta que responde | Cómo |
| --- | --- | --- |
| **BKT** (*Bayesian Knowledge Tracing*) | ¿Cuánto domina? | Estima la probabilidad de dominar cada habilidad y se actualiza con cada respuesta |
| **Elo** | ¿Qué tan difícil? | Elige casos con 60 a 80 % de probabilidad de acierto: ni aburrido ni frustrante |
| **LinUCB** | ¿Qué juego le sirve? | Aprende qué formato le funciona a cada persona. Su recompensa es lo aprendido, nunca la XP |

El reto va a la habilidad más débil de la dimensión más débil. Si hay un repaso vencido, va primero.

## Evaluación de impacto

La confianza se mide jugando, no preguntando. Cuatro juegos clásicos de economía del comportamiento (*Confía y triplica*, *Reparte*, *La oferta* y *Fondo común*) usan diez fichas y decisiones reales entre colegas, con consentimiento previo. Miden; no enseñan ni califican.

Para saber si practicar **causa** más confianza, un sorteo invita a la mitad de las personas a practicar más. Luego se comparan los índices de ambos grupos frente a la línea base: el resultado principal es el efecto de la invitación (ITT) y el secundario, el efecto en quienes sí practican (LATE). Todo el impacto que se muestra hoy es simulado; los resultados reales llegan con el piloto.

## Arquitectura

Una sola API en el centro: la app nunca habla directamente con la IA.

```mermaid
flowchart LR
  U[Servidor público o admin<br/>celular o computador] --> W[App y panel<br/>React · Vite · PWA<br/>Vercel]
  W --> A[API FastAPI<br/>Python 3.12 · Vercel]
  W --> S[Supabase Auth<br/>Google · correo]
  A --> DB[(PostgreSQL<br/>Supabase)]
  A --> C[Claude · Anthropic<br/>Haiku y Sonnet]
  A --> M[Resend<br/>correos de la cuenta]
  DB -- pg_cron --> A
  W -. estáticos .-> R[Audios, reels y sonidos<br/>pregenerados]
```

| Capa | Tecnología |
| --- | --- |
| App y panel | React 19, Vite y TypeScript; PWA con notificaciones web; desplegada en Vercel |
| API | FastAPI, Python 3.12, SQLAlchemy 2 y Pydantic v2; desplegada en Vercel |
| Datos | PostgreSQL en Supabase, con migraciones de Alembic y seguridad por fila |
| Ingreso | Supabase Auth. La API verifica el token en cada petición y lee el rol de la tabla `perfiles`; el front nunca lo envía |
| IA | Claude por la API de Anthropic, con un modelo por tarea: **Haiku** para el ciudadano, el chat y el evaluador, y **Sonnet** solo cuando el evaluador duda o para contenido que revisa una persona. Tope de gasto diario y registro del costo de cada llamada |
| Correo | Resend, desde un dominio verificado, para la confirmación de la cuenta y la bienvenida |
| Tareas programadas | `pg_cron` y `pg_net` en Supabase: emparejamiento de los juegos de confianza y notificaciones |
| Contenedores | `api/Dockerfile` y `docker-compose.yml` para desarrollo local |

**Propuesta para la Alcaldía:** el mismo código en Azure, con Microsoft Entra ID (cuenta institucional), Static Web Apps, Container Apps con la misma imagen Docker de la API, Container Apps Jobs para las tareas programadas, PostgreSQL Flexible con pgvector, y Front Door con Blob Storage para los archivos estáticos.

**Costo estimado por servidor al mes,** con infraestructura e IA: US$0,31 con 500 servidores, US$0,16 con 5.000 y US$0,12 con 20.000. El detalle y la comparación entre usar siempre el mejor modelo o un modelo por tarea están en el [PRD](docs/PRD.md).

## Privacidad y ética

- **Ningún dato personal llega al modelo de IA.** Un filtro rechaza correos, teléfonos y números de documento antes de cada llamada.
- **El admin solo ve agregados de 10 personas o más.** Los puntajes no sirven para evaluar el desempeño.
- **Las preguntas generadas con IA necesitan aprobación humana** antes de publicarse.
- **Encargados del tratamiento declarados:** Supabase, Vercel y Resend, en Estados Unidos, nombrados en el texto de autorización. A Resend solo llegan el correo y el primer nombre.
- **Sin conexión con Power BI:** los agregados se exportan a CSV.
- **Contenido generado con IA rotulado:** las ilustraciones no muestran personas reales ni logos, y las voces y los sonidos están acreditados.

## Calidad

- **Integración continua en cada cambio:** 1.689 pruebas de la API (pytest), 398 del front (Vitest), build del front y validación de los contratos JSON Schema con sus ejemplos.
- **Solo `main` despliega,** y se llega a `main` por pull request con la CI en verde.
- **Contratos primero:** la API y el front comparten los esquemas de `contratos/`, que validan en CI.

## Estructura del repositorio

```text
api/            API FastAPI: rutas, motor adaptativo, agentes de IA, correo y migraciones de Alembic
web/            App del servidor público y panel de la Secretaría (React + Vite), con mocks para trabajar sin back
contratos/      Contratos de la API en JSON Schema y ejemplos validados en CI
contenido/      Casos, juegos, preguntas, rúbrica y datos de simulación
docs/           PRD, especificación técnica, identidad visual y contexto del reto
presentacion/   Presentación para el jurado y grafo del proyecto
```

## Arrancar en local

Requisitos: Python 3.12, Node 22 y Docker.

```bash
# Base de datos local (PostgreSQL con pgvector)
docker compose up -d db

# API
cd api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # DATABASE_URL, SUPABASE_*, DEMO_* y, opcionales, ANTHROPIC_API_KEY y RESEND_API_KEY
alembic upgrade head
uvicorn app.main:app --reload   # http://localhost:8000/salud

# App
cd web
npm install
cp .env.example .env            # VITE_API_URL y VITE_SUPABASE_*, o VITE_USE_MOCKS=true para usarla sin back
npm run dev                     # http://localhost:5173
```

Sin `ANTHROPIC_API_KEY`, los juegos con IA responden con un aviso y el resto funciona. Sin `RESEND_API_KEY`, no se envía el correo de bienvenida. El despliegue paso a paso está en la [especificación técnica](docs/SPEC.md).

## Estado y próximos pasos

**En producción y probado (13 de diciembre de 2026):** app y API en línea con la base conectada; ingreso con Google, correo y cuentas demo; registro con autorización de datos; sesión diaria armada por el motor; juegos, chat con el Manual y llamadas con audio; racha, XP, liga e insignias; juegos de confianza; y paneles de aprendizaje e impacto.

**Lo que falta,** y solo se puede hacer con la Alcaldía:

| Etapa | Objetivo |
| --- | --- |
| Lista para piloto | Revisión de un formador para el contenido generado con IA, calibración del evaluador con unas 100 respuestas reales, activación del ingreso institucional y validación jurídica de la transferencia de datos |
| Piloto cerrado | Una entidad, unos 50 servidores y línea base de confianza |
| Piloto ampliado | 500 servidores, confianza medida en las semanas 4 y 8, informe con efectos reales (ITT y LATE) y costo real de la IA |
| Integración | Paso a Azure con Entra ID e interoperabilidad con los sistemas del Distrito y los registros de capacitación |

## Documentación

| Documento | Contenido |
| --- | --- |
| [docs/PRD.md](docs/PRD.md) | **Qué** se construyó y **por qué**: problema, usuarios, requisitos, juegos, arquitectura, Azure y costos, viabilidad y riesgos |
| [docs/SPEC.md](docs/SPEC.md) | **Cómo** está construido: API, base de datos, algoritmos, agentes de IA, despliegue y sistema de diseño |
| [presentacion/](presentacion/) | Presentación para el jurado en [PDF](presentacion/ConfiApp-presentacion.pdf) y en HTML (`index.html`, se abre en el navegador), y el grafo del proyecto (`grafo.html`) |
| [contratos/](contratos/) | Contratos de la API en JSON Schema |
| [AGENTS.md](AGENTS.md) | Reglas para los agentes de código que trabajan en el repositorio |
| [Figma](https://www.figma.com/design/a1O1v2WufF0j3bmauVz9VK) | Pantallas del MVP y referencias de diseño |

## Equipo

**Equipo Soluciones.** Lo construimos en 36 horas con Scrum, en seis sprints de unas tres horas, cada uno cerrado con un MVP desplegado. Cada persona dirigió varios agentes de código en paralelo, uno por tarea y cada uno en su propia rama.

| Persona | Rol |
| --- | --- |
| Javier | Product Owner: producto, back, despliegue y agentes de IA |
| Valentina | Diseño UX/UI e identidad visual |
| Daniel | Presentación y grafo del proyecto |
| Javier S. | Ilustraciones y animaciones |

## Cómo contribuir

1. Crea una rama desde `main` para cada tarea.
2. Lee [AGENTS.md](AGENTS.md) y la [especificación técnica](docs/SPEC.md). Si vas a cambiar `contratos/`, avísale al equipo.
3. Abre un pull request pequeño, con pruebas y la CI en verde, y pide revisión a otra persona.

## Licencia

El código se publica bajo la [licencia MIT](LICENSE).

El *Manual de Servicio a la Ciudadanía* es de la Alcaldía Mayor de Bogotá y se cita con fines formativos. El nombre, el logo y la identidad visual de ConfiApp son del Equipo Soluciones. Las ilustraciones, voces y sonidos generados con IA están rotulados como tales.

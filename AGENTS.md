# Reglas para agentes de código — ConfiApp

Lee esto antes de escribir código. Después lee [docs/SPEC.md](docs/SPEC.md) y la carpeta `contratos/`.

## Stack
- Back: Python 3.12 + FastAPI en `api/`, SQLAlchemy 2 + Alembic, Pydantic v2.
- Front: React + Vite + TypeScript en `web/`.
- Base de datos: PostgreSQL con pgvector (Supabase en la hackathon).
- Despliegue gratis: Vercel (front y API, dos proyectos del mismo repo), Supabase (base, archivos e ingreso).
- Ingreso: Supabase Auth con Google y Microsoft. Dos roles: `usuario` y `admin` (ver [SPEC §14](docs/SPEC.md)).

## Reglas
- Trabaja solo en la carpeta de tu issue. Si necesitas tocar otra, dilo en el PR.
- `contratos/` es la fuente de verdad entre equipos: no la cambies sin que el issue lo pida.
- Toda configuración entra por variables de entorno. Nunca escribas claves en el código.
- Casos, ciudadanos y datos de ejemplo son ficticios; de quien entra solo se guarda nombre, correo y proveedor.
- Errores con `ErrorApi` de `api/app/errores.py`; sesión de base con `obtener_sesion` de `api/app/db/sesion.py`.
- La API verifica el token de Supabase en cada solicitud y lee el rol de la tabla `perfiles`. Nunca confíes en un rol que mande el front.
- La salida de un modelo de lenguaje siempre se valida contra su schema y se muestra como texto.
- Textos de la interfaz en español de Colombia, con tono de juego y lenguaje claro.
- Toda pantalla funciona en celular (390 px) y en computador (1280 px). Colores, letra y componentes: [SPEC §15](docs/SPEC.md).
- Commits en español y en imperativo.

## Antes de terminar
- Corre las pruebas: `pytest` en `api/` (con `requirements-dev.txt`), `npm test` y `npm run build` en `web/`. La CI corre lo mismo en cada PR.
- Las pruebas del motor deben reproducir los valores del SPEC (§8).
- Deja el PR con un resumen corto: qué cambió, cómo se probó y qué falta.

## Despliegue
- Solo `main` despliega (Vercel, dos proyectos: `cuidadores-play` y `cuidadores-api`).
- Vercel bloquea el despliegue de un commit cuyo autor no está en el equipo de Vercel; GitHub lo marca «Deployment was blocked». Si alguien de fuera del equipo fusiona en `main`, su cambio sale a producción con la siguiente fusión de alguien del equipo: avísale a Javier para que la haga.

## Trabajar en paralelo
Cada issue va en su propio *worktree* para que dos agentes no toquen los mismos archivos:

```bash
git worktree add ../hac-7 -b hac-7-auth
# abrir el agente dentro de ../hac-7
git worktree remove ../hac-7   # al fusionar
```

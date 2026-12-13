"""Punto de entrada de la API de ConfiApp (local: uvicorn app.main:app; Vercel lo detecta solo)."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import errores
from app.config import config
from app.routers import admin, demo, practica, salud
from app.routers import documentos
from app.routers import preguntas as preguntas_usuario
from app.routers import preguntas_admin
from app.routers import notificaciones
from app.routers import sesion
from app.routers import confianza
from app.routers import conversacion, traducelo
from app.routers import impacto
from app.routers import juegos
from app.routers import gamificacion, aprendizaje
from app.routers import chat
from app.routers import registro
from app.routers import uso_ia


def crear_app() -> FastAPI:
    cfg = config()
    app = FastAPI(title="ConfiApp API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.origenes,
        allow_origin_regex=cfg.cors_origin_regex or None,
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type"],
    )
    errores.registrar(app)
    app.include_router(salud.router)
    app.include_router(demo.router)
    app.include_router(admin.router)
    app.include_router(preguntas_usuario.router)
    app.include_router(practica.router)
    app.include_router(documentos.router)
    app.include_router(preguntas_admin.router)
    app.include_router(notificaciones.router)
    app.include_router(sesion.router)
    app.include_router(confianza.router)
    app.include_router(conversacion.router)
    app.include_router(traducelo.router)
    app.include_router(impacto.router)
    app.include_router(juegos.router)
    app.include_router(gamificacion.router)
    app.include_router(aprendizaje.router)
    app.include_router(chat.router)
    app.include_router(registro.router)
    app.include_router(uso_ia.router)
    return app


app = crear_app()

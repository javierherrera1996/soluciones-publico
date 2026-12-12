"""Punto de entrada de la API de Cuidadores Play (local: uvicorn app.main:app; Vercel lo detecta solo)."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import errores
from app.config import config
from app.routers import admin, demo, practica, salud


def crear_app() -> FastAPI:
    cfg = config()
    app = FastAPI(title="Cuidadores Play API", version="0.1.0")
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
    app.include_router(practica.router)
    return app


app = crear_app()

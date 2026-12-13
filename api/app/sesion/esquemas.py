"""Salida de GET /v1/sesion/hoy (`contratos/schemas/sesion_hoy.schema.json`)."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.motor.esquemas import Dimension

Momento = Literal["calentamiento", "reto", "bonus"]
JuegoSesion = Literal["pregunta_manual", "que_le_falto", "la_fila", "termometro", "conversacion", "traducelo_claro"]


class MomentoSesion(BaseModel):
    momento: Momento
    juego: JuegoSesion
    tipo: Literal["rapido", "decidir", "producir"]
    habilidad_id: str
    habilidad: str = Field(description="Nombre de la habilidad, para mostrar.")
    dimension: Dimension
    p_dominio: float = Field(ge=0, le=1, description="P(L) de la habilidad ahora.")
    motivo: Literal["repaso", "mas_debil"]
    ruta: str = Field(description="Pantalla del juego con ?habilidad=&momento= (contrato común de rutas).")
    estado: Literal["pendiente", "hecho"]
    xp_doble: bool
    cantidad: int = Field(ge=1, description="Preguntas o rondas que cuentan como hecho.")


class PausaActiva(BaseModel):
    ruta: str
    motivo: str


class SesionHoy(BaseModel):
    fecha: date = Field(description="Día de la sesión, en hora de Bogotá.")
    momentos: list[MomentoSesion]
    hechos: int = Field(ge=0)
    total: int = Field(ge=1)
    completa: bool = Field(description="El calentamiento y el reto están hechos (el bonus es opcional).")
    pausa_activa: PausaActiva | None

"""Salida del panel de aprendizaje: `contratos/schemas/aprendizaje_panel.schema.json`.

Toda cifra sale de 10 personas o más. Un grupo más pequeño trae `pequeno: true` y sus cifras en null: el front
muestra «grupo pequeño».
"""

from datetime import date, datetime

from typing import Literal

from pydantic import BaseModel, Field

Dimension = str


class Sinteticos(BaseModel):
    incluidos: bool
    personas: int = Field(ge=0)
    aviso: str | None


class UsoSemana(BaseModel):
    semana: date
    personas_activas: int | None = Field(ge=0)
    pequeno: bool


class UsoMensual(BaseModel):
    personas: int | None = Field(ge=0)  # registradas
    personas_activas: int | None = Field(ge=0)  # con práctica en los últimos 30 días
    porcentaje: float | None = Field(ge=0, le=100)
    habito_pct: float | None = Field(ge=0, le=100)  # practicaron 3 días o más en los últimos 7
    racha_media: float | None = Field(ge=0)  # entre quienes tienen racha
    pequeno: bool


class Uso(BaseModel):
    semanas: list[UsoSemana]
    activo_mensual: UsoMensual


class EntidadPanel(BaseModel):
    entidad: str
    personas: int | None = Field(ge=0)
    activas_semana: int | None = Field(ge=0)
    practicas_semana: int | None = Field(ge=0)
    practicas_por_persona: float | None = Field(ge=0)
    habilidad_mas_debil: str | None
    pequeno: bool


class DominioGrupo(BaseModel):
    id: str
    nombre: str
    personas: int | None = Field(ge=0)
    p_dominio: float | None = Field(ge=0, le=1)
    dominadas_pct: float | None = Field(ge=0, le=100)
    pequeno: bool


class HabilidadPanel(DominioGrupo):
    dimension: Dimension


class RepasoPanel(BaseModel):
    dias: int = Field(ge=1)
    respuestas: int | None = Field(ge=0)
    personas: int | None = Field(ge=0)
    aciertos_pct: float | None = Field(ge=0, le=100)
    pequeno: bool


class JuegoPanel(BaseModel):
    juego: str
    nombre: str
    tipo: str
    partidas: int | None = Field(ge=0)
    personas: int | None = Field(ge=0)
    pequeno: bool


class IndicadorOficial(BaseModel):
    """Uno de los 4 indicadores oficiales del reto («Métricas oficiales de apropiación e impacto»).

    `estado`: «dato_real», «sinteticos» (incluye jugadores sintéticos de la demo) o «pendiente» (aún no hay con qué
    medirlo). Con menos de 10 personas, `pequeno` y `valor` en null."""

    id: Literal["uso_activo_mensual", "recordacion_3_meses", "cuidadores_recurrentes", "satisfaccion_laboral"]
    nombre: str
    valor: float | None
    unidad: Literal["porcentaje", "puntos"]
    denominador: int | None = Field(ge=0)
    denominador_texto: str
    periodo: str
    estado: Literal["dato_real", "sinteticos", "pendiente"]
    pequeno: bool
    definicion: str
    nota: str | None = None
    detalle: str | None = None


class PanelAprendizaje(BaseModel):
    """GET /v1/panel/aprendizaje."""

    generado: datetime
    minimo_grupo: int = Field(ge=1)
    sinteticos: Sinteticos
    indicadores: list[IndicadorOficial]
    uso: Uso
    entidades: list[EntidadPanel]
    dimensiones: list[DominioGrupo]
    habilidades: list[HabilidadPanel]
    recordacion: RepasoPanel
    repasos: list[RepasoPanel]
    juegos: list[JuegoPanel]

"""Entradas de las rutas de juegos (contratos `juego_*_respuesta` y `juego_leccion`). Las salidas son los dicts
del servicio; sus formas las fijan los contratos `juego_*` y las pruebas las validan contra ellos."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Momento = Literal["calentamiento", "reto", "bonus"]
IdCorto = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=40)]
IdPregunta = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=80)]


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    momento: Momento | None = None


class RespuestaQueLeFalto(_Entrada):
    marcadas: list[IdCorto] = Field(max_length=6)


class RespuestaTermometro(_Entrada):
    elegidas: list[IdCorto] = Field(min_length=1, max_length=6)


class RespuestaLaFila(_Entrada):
    orden: list[IdCorto] = Field(min_length=4, max_length=6)


class Leccion(_Entrada):
    preguntas: list[IdPregunta] = Field(min_length=1, max_length=20)

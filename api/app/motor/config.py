"""Configuración del motor (SPEC §3 y §8.3). Entra por variables de entorno con el prefijo MOTOR_.

- `MOTOR_DIAS_REPASO`: días después de dominar una habilidad en que toca repasarla, separados por coma.
  Por defecto `1,3,7,90`; el repaso de los 90 días alimenta el indicador oficial «Recordación a 3 meses».
- `MOTOR_HABILIDADES_NUEVAS_POR_DIA`: cuántas habilidades nuevas puede empezar una persona en un día (hora de
  Bogotá). Por defecto 1. No se aplica a las cuentas demo (SPEC §8.3).
"""

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DIAS_REPASO = (1, 3, 7, 90)
HABILIDADES_NUEVAS_POR_DIA = 1


def leer_dias(texto: str) -> tuple[int, ...]:
    """'1,3,7,90' → (1, 3, 7, 90): enteros positivos, sin repetir y en orden. Lanza ValueError si no se puede."""
    partes = [p.strip() for p in texto.split(",") if p.strip()]
    if not partes or not all(p.isdigit() and int(p) > 0 for p in partes):
        raise ValueError(f"MOTOR_DIAS_REPASO debe ser una lista de días positivos separados por coma, no {texto!r}")
    return tuple(sorted({int(p) for p in partes}))


class ConfigMotor(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="MOTOR_", extra="ignore")

    dias_repaso: str = ",".join(map(str, DIAS_REPASO))
    habilidades_nuevas_por_dia: int = Field(default=HABILIDADES_NUEVAS_POR_DIA, ge=1)

    @field_validator("dias_repaso")
    @classmethod
    def _dias_validos(cls, valor: str) -> str:
        leer_dias(valor)
        return valor

    @property
    def dias(self) -> tuple[int, ...]:
        return leer_dias(self.dias_repaso)


@lru_cache
def config_motor() -> ConfigMotor:
    return ConfigMotor()

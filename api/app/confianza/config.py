"""Configuración de los juegos de confianza y del pop-up aleatorio (SPEC §3). Entra por variables de entorno.

- `POPUP_PROBABILIDAD`: probabilidad de que a una persona le toque la invitación extra a practicar (la Z del 2SLS,
  decisión D17). Por defecto 0,5. Se sortea una sola vez por persona.
- `CONFIANZA_ACTIVA`: con `false` se apagan los juegos de confianza (decisión D3: un módulo que se puede apagar);
  sus rutas responden `NO_DISPONIBLE`. El pop-up y el registro de inicios de práctica siguen funcionando.
"""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

POPUP_PROBABILIDAD = 0.5


class ConfigConfianza(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    popup_probabilidad: float = Field(default=POPUP_PROBABILIDAD, ge=0, le=1)
    confianza_activa: bool = True


@lru_cache
def config_confianza() -> ConfigConfianza:
    return ConfigConfianza()

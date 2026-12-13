"""Configuración de la API. Todo entra por variables de entorno (SPEC §3)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = ""
    cors_origins: str = "http://localhost:5173"
    cors_origin_regex: str = ""
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_jwt_secret: str = ""
    demo_usuario_correo: str = ""
    demo_admin_correo: str = ""
    demo_clave: str = ""
    # Solo para scripts/crear_demo.py. Ninguna ruta la usa: salta el RLS y nunca va a Vercel ni al front.
    supabase_service_role_key: str = ""
    # Sprint 3. Vacías por defecto: sin ellas, la ruta que las necesita responde NO_DISPONIBLE.
    anthropic_api_key: str = ""  # la IA que propone preguntas a partir de un documento
    vapid_clave_publica: str = ""  # push: la pública va al navegador (GET /v1/notificaciones/clave)
    vapid_clave_privada: str = ""  # push: firma los envíos; nunca sale de la API
    vapid_correo: str = ""  # push: contacto que exige VAPID (mailto:)
    cron_secreto: str = ""  # POST /v1/interno/notificaciones/despachar exige X-Cron-Secreto igual a este
    # Correo de bienvenida por Resend (13-dic). Sin la llave no se envía nada; nunca va al front.
    resend_api_key: str = ""
    correo_remitente: str = "ConfiApp <no-responder@confia.javierherreraai.com>"
    app_url: str = "https://cuidadores-play.vercel.app"  # a donde lleva el botón «Empezar a practicar»

    @property
    def origenes(self) -> list[str]:
        """Orígenes permitidos por CORS, separados por coma en CORS_ORIGINS."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def url_base(self) -> str:
        """DATABASE_URL con el driver psycopg 3, aunque venga como postgresql:// (así la entrega Supabase)."""
        url = self.database_url.strip()
        for prefijo in ("postgres://", "postgresql://"):
            if url.startswith(prefijo):
                return "postgresql+psycopg://" + url[len(prefijo):]
        return url


@lru_cache
def config() -> Config:
    return Config()

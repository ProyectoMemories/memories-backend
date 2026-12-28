"""Configuración de la API, leída solo de variables de entorno (CLAUDE.md §10)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    """Lo mínimo para conectarse a la base. Lo usan la API y Alembic."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Formato: postgresql+psycopg://usuario:clave@host:puerto/base
    database_url: str

    @field_validator("database_url")
    @classmethod
    def _psycopg_driver(cls, value: str) -> str:
        if not value.startswith("postgresql+psycopg://"):
            raise ValueError("debe empezar con postgresql+psycopg://")
        return value


class StorageSettings(DatabaseSettings):
    """La base y el almacenamiento S3 de las fotos (D63): MinIO en local,
    cualquier S3 después, cambiando solo estas variables. Sin endpoint se usa
    el de AWS. Lo usan la API y el comando de limpieza (D98)."""

    s3_endpoint_url: str | None = None
    s3_region: str = "us-east-1"
    s3_access_key_id: str = ""
    s3_secret_access_key: SecretStr = SecretStr("")
    s3_bucket: str = ""


class Settings(StorageSettings):
    app_env: Literal["development", "test", "production"] = "development"

    # Único origen al que CORS deja llamar a la API: el de la app web
    # (CLAUDE.md §9). Es obligatorio para que nadie despliegue sin pensarlo.
    # También es la base de los enlaces que van en los correos.
    web_app_origin: str

    # Firma los tokens (JWT de acceso y enlaces de los correos). Larga y
    # aleatoria; nunca la misma en desarrollo y en producción.
    secret_key: str = Field(min_length=32)

    # Versión vigente de la política de privacidad que se acepta al registrarse
    # (RN-50). El texto de la política está pendiente (P27).
    privacy_policy_version: str = Field(min_length=1, max_length=50)

    # Correo saliente. En desarrollo apunta a Mailpit (D62-C).
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    email_from: str = "Memories <no-reply@memories.local>"

    # Redis del límite de intentos, compartido por todos los procesos (D77).
    # Formato: redis://:clave@host:puerto/0. Sin ella (pruebas, API sin Docker)
    # se cuenta en la memoria del proceso. SecretStr: lleva la contraseña y no
    # debe salir si alguien imprime la configuración.
    redis_url: SecretStr | None = None

    # Cada cuántos minutos la API borra las cuentas que pidieron eliminarse
    # hace 30 días o más (RN-14, D89). 0 la apaga (las pruebas lo usan).
    account_purge_interval_minutes: int = Field(default=60, ge=0)

    # Cada cuántos minutos la API borra los archivos que ya no tienen foto
    # (D97, D98). 0 la apaga (las pruebas lo usan).
    storage_cleanup_interval_minutes: int = Field(default=60, ge=0)

    # Recuerdos (D108). El tope por usuario es provisional hasta que haya
    # planes (RN-59); el de fotos por recuerdo es RN-31. Un recuerdo que lleva
    # más de estos minutos generándose se ve como fallido (la API se reinició).
    # Topes: hay plantillas de collage de 1 a 10 fotos (P2), y la limpieza de
    # páginas espera una hora antes de borrar lo que está a medio armar.
    max_memories_per_user: int = Field(default=200, ge=1)
    max_photos_per_memory: int = Field(default=10, ge=1, le=10)
    memory_generation_timeout_minutes: int = Field(default=10, ge=1, le=60)

    # Archivo local de superusuarios (D90). Vacío: no se lee ninguno.
    superusers_file: str = ""

    # Buscador de lugares de las fotos (D99 P1): Nominatim u otro servidor
    # compatible, sin tocar el código. Su política pide un contacto real en
    # cada consulta: cada integrante pone el suyo en su .env. Sin contacto,
    # buscar lugares responde 503 (la API arranca igual).
    geocoder_base_url: str = "https://nominatim.openstreetmap.org"
    geocoder_contact: str = ""

    @field_validator("geocoder_base_url")
    @classmethod
    def _http_only(cls, value: str) -> str:
        if not value.startswith(("https://", "http://")):
            raise ValueError("debe empezar con https:// o http://")
        return value

    @field_validator("web_app_origin")
    @classmethod
    def _single_explicit_origin(cls, value: str) -> str:
        if value == "*" or "," in value:
            raise ValueError("debe ser un solo origen, nunca '*'")
        if not value.startswith(("http://", "https://")):
            raise ValueError("debe empezar con http:// o https://")
        if value.endswith("/"):
            raise ValueError("no debe terminar en '/': el navegador lo compara exacto")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # los valores vienen del entorno

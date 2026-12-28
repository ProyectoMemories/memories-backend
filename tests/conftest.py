"""Fixtures comunes: configuración, cliente HTTP y base de pruebas en PostgreSQL."""

import os
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import boto3
import psycopg
import pytest
import redis
from alembic import command
from alembic.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from fastapi.testclient import TestClient
from psycopg import sql
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

from app.main import create_app
from app.modules.albums.adapters.services.s3_photo_storage import S3PhotoStorage
from app.shared.frameworks.config import Settings
from app.shared.use_cases.ports import EmailDeliveryError, EmailMessage
from tests.modules.albums.use_cases.photo_fakes import FakePhotoStorage
from tests.modules.albums.use_cases.place_fakes import FakeGeocoder
from tests.modules.memories.use_cases.fakes import FakePageStorage

ROOT = Path(__file__).resolve().parents[1]

WEB_APP_ORIGIN = "http://localhost:3000"
# La API no se conecta a la base en las pruebas que usan `client`.
DATABASE_URL = "postgresql+psycopg://memories:memories@localhost:5432/memories"
SECRET_KEY = "clave-solo-para-pruebas-con-mas-de-32-caracteres"
PRIVACY_POLICY_VERSION = "2026-11-borrador"


def make_settings(database_url: str = DATABASE_URL) -> Settings:
    return Settings(
        app_env="test",
        web_app_origin=WEB_APP_ORIGIN,
        database_url=database_url,
        secret_key=SECRET_KEY,
        privacy_policy_version=PRIVACY_POLICY_VERSION,
        # Explícito: si el .env trae REDIS_URL, las pruebas igual cuentan en
        # memoria y no se pisan entre ellas en el Redis real.
        redis_url=None,
        # La purga automática no corre en las pruebas: se prueba aparte.
        account_purge_interval_minutes=0,
        # Ni el archivo local de superusuarios (D90): se prueba aparte.
        superusers_file="",
        # Ni la limpieza de archivos (D97): se prueba aparte.
        storage_cleanup_interval_minutes=0,
    )


class FakeEmailSender:
    """Guarda los correos en una lista en lugar de enviarlos.

    Con `failing = True` simula un servidor de correo caído.
    """

    def __init__(self) -> None:
        self.sent: list[EmailMessage] = []
        self.failing = False

    def send(self, message: EmailMessage) -> None:
        if self.failing:
            raise EmailDeliveryError("SMTP apagado")
        self.sent.append(message)


@pytest.fixture
def settings() -> Settings:
    return make_settings()


@pytest.fixture
def photo_storage() -> FakePhotoStorage:
    """S3 en memoria para la API; el adaptador real se prueba contra MinIO."""
    return FakePhotoStorage()


@pytest.fixture
def page_storage() -> FakePageStorage:
    """S3 en memoria para las páginas de los recuerdos."""
    return FakePageStorage()


@pytest.fixture
def geocoder() -> FakeGeocoder:
    """Buscador de lugares falso: las pruebas nunca llaman a Nominatim (D99)."""
    return FakeGeocoder()


@pytest.fixture
def client(
    settings: Settings,
    photo_storage: FakePhotoStorage,
    page_storage: FakePageStorage,
    geocoder: FakeGeocoder,
) -> TestClient:
    app = create_app(
        settings,
        email_sender=FakeEmailSender(),
        photo_storage=photo_storage,
        geocoder=geocoder,
        page_storage=page_storage,
    )
    return TestClient(app)


# ─── Base de pruebas (PostgreSQL real) ─────────────────────────────────────
# Su nombre debe terminar en `_test`: se borra y se crea de nuevo en cada
# corrida, así que nunca toca tus datos de desarrollo.


class _TestDatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    test_database_url: str | None = None
    test_redis_url: str | None = None
    # MinIO de pruebas (A4a). En local basta TEST_S3_ENDPOINT_URL: usa el
    # usuario de MinIO del mismo .env y un bucket propio.
    test_s3_endpoint_url: str | None = None
    test_s3_bucket: str = "memories-photos-test"
    test_s3_access_key_id: str | None = None
    test_s3_secret_access_key: str | None = None
    minio_root_user: str = ""
    minio_root_password: str = ""


def _alembic_config(url: str) -> Config:
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    config.attributes["configure_logger"] = False
    return config


def _libpq_url(url: str) -> str:
    """psycopg no entiende el prefijo `postgresql+psycopg://` de SQLAlchemy."""
    return (
        make_url(url).set(drivername="postgresql").render_as_string(hide_password=False)
    )


@pytest.fixture(scope="session")
def database_url() -> str:
    url = _TestDatabaseSettings().test_database_url
    if not url:
        if os.environ.get("CI"):
            pytest.fail("En el CI falta TEST_DATABASE_URL")
        pytest.skip(
            "Falta TEST_DATABASE_URL en tu .env. Levanta la base con "
            "`docker compose up -d db` (ver README)."
        )

    name = make_url(url).database or ""
    if not name.endswith("_test"):
        pytest.fail(f"La base de pruebas debe terminar en '_test' (es '{name}')")

    # Se recrea la base desde cero conectándose a la base 'postgres'.
    admin_url = _libpq_url(
        make_url(url).set(database="postgres").render_as_string(hide_password=False)
    )
    try:
        with psycopg.connect(admin_url, autocommit=True) as admin:
            admin.execute(
                sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(
                    sql.Identifier(name)
                )
            )
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    except psycopg.OperationalError as error:
        if os.environ.get("CI"):
            raise
        pytest.skip(f"No se pudo conectar a PostgreSQL: {error}")
    return url


@pytest.fixture(scope="session")
def alembic_config(database_url: str) -> Config:
    return _alembic_config(database_url)


@pytest.fixture(scope="session")
def migrated_db(database_url: str, alembic_config: Config) -> str:
    command.upgrade(alembic_config, "head")
    return _libpq_url(database_url)


# ─── API contra la base de pruebas ─────────────────────────────────────────


@pytest.fixture
def outbox() -> FakeEmailSender:
    return FakeEmailSender()


@pytest.fixture
def db_client(
    migrated_db: str,
    database_url: str,
    outbox: FakeEmailSender,
    photo_storage: FakePhotoStorage,
    page_storage: FakePageStorage,
    geocoder: FakeGeocoder,
) -> Iterator[TestClient]:
    """Cliente con la API conectada a la base de pruebas.

    La API confirma sus transacciones, así que al terminar se vacían las tablas.
    """
    app = create_app(
        make_settings(database_url),
        email_sender=outbox,
        photo_storage=photo_storage,
        geocoder=geocoder,
        page_storage=page_storage,
    )
    with TestClient(app) as test_client:
        yield test_client
    app.state.sessionmaker.kw["bind"].dispose()
    with psycopg.connect(migrated_db, autocommit=True) as connection:
        # TRUNCATE no pasa por el trigger de D94: tag no cuelga de app_user.
        connection.execute("TRUNCATE app_user, tag CASCADE")


# ─── Redis de pruebas (D77) ────────────────────────────────────────────────
# Las pruebas usan claves propias y nunca vacían la base: se puede apuntar al
# mismo Redis de desarrollo.


@pytest.fixture(scope="session")
def redis_client() -> Iterator[redis.Redis]:
    url = _TestDatabaseSettings().test_redis_url
    if not url:
        if os.environ.get("CI"):
            pytest.fail("En el CI falta TEST_REDIS_URL")
        pytest.skip(
            "Falta TEST_REDIS_URL en tu .env. Levanta Redis con "
            "`docker compose up -d redis` (ver README)."
        )
    client = redis.Redis.from_url(url)
    try:
        client.ping()
    except redis.RedisError as error:
        if os.environ.get("CI"):
            raise
        pytest.skip(f"No se pudo conectar a Redis: {error}")
    yield client
    client.close()


# ─── MinIO de pruebas (A4a, D63) ───────────────────────────────────────────
# Bucket propio y una carpeta nueva por test: nunca toca el de desarrollo.


@dataclass(frozen=True)
class S3TestConfig:
    endpoint_url: str
    bucket: str
    access_key_id: str
    secret_access_key: str


@pytest.fixture(scope="session")
def s3_settings() -> S3TestConfig:
    env = _TestDatabaseSettings()
    if not env.test_s3_endpoint_url:
        if os.environ.get("CI"):
            pytest.fail("En el CI falta TEST_S3_ENDPOINT_URL")
        pytest.skip(
            "Falta TEST_S3_ENDPOINT_URL en tu .env. Levanta MinIO con "
            "`docker compose up -d minio` (ver README)."
        )
    return S3TestConfig(
        endpoint_url=env.test_s3_endpoint_url,
        bucket=env.test_s3_bucket,
        access_key_id=env.test_s3_access_key_id or env.minio_root_user,
        secret_access_key=env.test_s3_secret_access_key or env.minio_root_password,
    )


@pytest.fixture(scope="session")
def s3_storage(s3_settings: S3TestConfig) -> S3PhotoStorage:
    client = boto3.client(
        "s3",
        endpoint_url=s3_settings.endpoint_url,
        region_name="us-east-1",
        aws_access_key_id=s3_settings.access_key_id,
        aws_secret_access_key=s3_settings.secret_access_key,
    )
    try:
        client.head_bucket(Bucket=s3_settings.bucket)
    except ClientError:
        client.create_bucket(Bucket=s3_settings.bucket)
    except BotoCoreError as error:
        if os.environ.get("CI"):
            raise
        pytest.skip(f"No se pudo conectar a MinIO: {error}")
    return S3PhotoStorage(
        bucket=s3_settings.bucket,
        endpoint_url=s3_settings.endpoint_url,
        region="us-east-1",
        access_key_id=s3_settings.access_key_id,
        secret_access_key=s3_settings.secret_access_key,
    )

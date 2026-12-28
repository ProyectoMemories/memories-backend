"""El almacenamiento de fotos y su limpieza: una vez o cada cierto tiempo (D98).

La usan el comando `clean_up_storage` (a mano) y la API al arrancar (cada
`STORAGE_CLEANUP_INTERVAL_MINUTES`). Cada corrida abre su propia sesión de base.
"""

import logging

from sqlalchemy.orm import Session, sessionmaker

from app.modules.albums.adapters.gateways.photo_gateway import SqlPhotoGateway
from app.modules.albums.adapters.services.s3_photo_storage import S3PhotoStorage
from app.modules.albums.use_cases.clean_up_storage import CleanUpStorage
from app.modules.albums.use_cases.photo_ports import PhotoStorage
from app.shared.entities.clock import Clock, utc_now
from app.shared.frameworks.config import StorageSettings
from app.shared.frameworks.periodic import run_periodically

logger = logging.getLogger(__name__)


def build_photo_storage(settings: StorageSettings) -> PhotoStorage:
    """S3 o MinIO según S3_ENDPOINT_URL (D63). No se conecta hasta usarlo."""
    return S3PhotoStorage(
        bucket=settings.s3_bucket,
        endpoint_url=settings.s3_endpoint_url,
        region=settings.s3_region,
        access_key_id=settings.s3_access_key_id,
        secret_access_key=settings.s3_secret_access_key.get_secret_value(),
    )


def clean_up_once(
    sessions: sessionmaker[Session], storage: PhotoStorage, clock: Clock = utc_now
) -> int:
    """Borra los archivos sin foto y devuelve cuántos. Solo se registra el número."""
    with sessions() as session:
        cleanup = CleanUpStorage(SqlPhotoGateway(session), storage, clock)
        deleted = cleanup.execute()
    logger.info("Limpieza de archivos de fotos: %d borrados", deleted)
    return deleted


async def clean_up_periodically(
    sessions: sessionmaker[Session], storage: PhotoStorage, interval_minutes: int
) -> None:
    """Corre la limpieza al arrancar y luego cada `interval_minutes`, hasta que
    la API se apaga: borrar lo que sobra es idempotente."""
    await run_periodically(
        lambda: clean_up_once(sessions, storage),
        interval_minutes,
        "La limpieza de archivos de fotos",
        logger,
    )

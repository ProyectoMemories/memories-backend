"""El almacenamiento de las páginas y su limpieza (design §4).

Corre junto con la de fotos, cada `STORAGE_CLEANUP_INTERVAL_MINUTES`. Cada
corrida abre su propia sesión de base.
"""

import logging

from sqlalchemy.orm import Session, sessionmaker

from app.modules.memories.adapters.gateways.memory_gateway import SqlMemoryGateway
from app.modules.memories.adapters.services.s3_page_storage import S3PageStorage
from app.modules.memories.use_cases.clean_up_pages import CleanUpPages
from app.modules.memories.use_cases.page_ports import (
    PageStorage,
)
from app.shared.entities.clock import Clock, utc_now
from app.shared.frameworks.config import StorageSettings
from app.shared.frameworks.periodic import run_periodically

logger = logging.getLogger(__name__)


def build_page_storage(settings: StorageSettings) -> PageStorage:
    """El mismo bucket que las fotos, bajo memories/ (D63)."""
    return S3PageStorage(
        bucket=settings.s3_bucket,
        endpoint_url=settings.s3_endpoint_url,
        region=settings.s3_region,
        access_key_id=settings.s3_access_key_id,
        secret_access_key=settings.s3_secret_access_key.get_secret_value(),
    )


def clean_up_pages_once(
    sessions: sessionmaker[Session], storage: PageStorage, clock: Clock = utc_now
) -> int:
    """Borra las páginas sin fila y devuelve cuántas. Solo se registra el número."""
    with sessions() as session:
        deleted = CleanUpPages(SqlMemoryGateway(session), storage, clock).execute()
    logger.info("Limpieza de páginas de recuerdos: %d borradas", deleted)
    return deleted


async def clean_up_pages_periodically(
    sessions: sessionmaker[Session], storage: PageStorage, interval_minutes: int
) -> None:
    """Corre la limpieza al arrancar y luego cada `interval_minutes`."""
    await run_periodically(
        lambda: clean_up_pages_once(sessions, storage),
        interval_minutes,
        "La limpieza de páginas de recuerdos",
        logger,
    )

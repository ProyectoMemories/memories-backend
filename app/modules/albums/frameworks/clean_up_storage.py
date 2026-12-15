"""Comando: borrar una vez los archivos de fotos que ya no tienen fila (D98).

    docker compose exec api python -m app.modules.albums.frameworks.clean_up_storage

La API ya la corre sola cada `STORAGE_CLEANUP_INTERVAL_MINUTES`; esto sirve
para correrla a mano.
"""

import logging

from app.modules.albums.frameworks.storage_cleanup import (
    build_photo_storage,
    clean_up_once,
)
from app.shared.frameworks.config import StorageSettings
from app.shared.frameworks.database import create_sessionmaker


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    settings = StorageSettings()  # type: ignore[call-arg]  # lee DATABASE_URL y S3_*
    sessions = create_sessionmaker(settings.database_url)
    try:
        return clean_up_once(sessions, build_photo_storage(settings))
    finally:
        # Un comando que termina cierra sus conexiones.
        sessions.kw["bind"].dispose()


if __name__ == "__main__":
    main()

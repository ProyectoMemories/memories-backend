"""Lo que comparten los casos de uso de fotos y portada (A4a)."""

import logging
import uuid
from collections.abc import Iterable

from app.modules.albums.entities.errors import PhotoNotFoundError
from app.modules.albums.entities.photo import Photo
from app.modules.albums.use_cases.photo_ports import (
    PhotoGateway,
    PhotoStorage,
    StorageError,
)

logger = logging.getLogger(__name__)


def delete_files_quietly(storage: PhotoStorage, keys: Iterable[str]) -> None:
    """Borra archivos de S3 sin cambiar la respuesta si falla (D97)."""
    keys = list(keys)
    try:
        storage.delete(keys)
    except StorageError:
        logger.warning("No se borraron %d archivos; los borra la limpieza", len(keys))


def find_photo(photos: PhotoGateway, album_id: uuid.UUID, photo_id: uuid.UUID) -> Photo:
    photo = photos.find(album_id, photo_id)
    if photo is None:
        raise PhotoNotFoundError
    return photo

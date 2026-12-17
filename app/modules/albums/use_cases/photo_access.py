"""Lo que comparten los casos de uso de fotos y portada (A4a, A4b)."""

import logging
import uuid
from collections.abc import Iterable

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.errors import (
    AlbumPermissionDeniedError,
    PhotoNotFoundError,
)
from app.modules.albums.entities.photo import Photo
from app.modules.albums.use_cases.photo_ports import (
    PhotoGateway,
    PhotoStorage,
    StorageError,
)
from app.modules.albums.use_cases.ports import AlbumAccess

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


def photo_to_change(
    photos: PhotoGateway,
    access: AlbumAccess,
    user_id: uuid.UUID,
    photo_id: uuid.UUID,
) -> Photo:
    """La foto, si esta cuenta puede borrarla o cambiarla (RN-54, RN-83).

    Un lector recibe 403 sin buscar la foto; una foto de otro álbum, 404 (D60).
    """
    if access.role is AlbumRole.VIEWER:
        raise AlbumPermissionDeniedError
    photo = find_photo(photos, access.album.id, photo_id)
    if not photo.can_be_changed_by(user_id, access.role):
        raise AlbumPermissionDeniedError
    return photo

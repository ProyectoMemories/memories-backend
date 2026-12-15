"""Casos de uso de las fotos de un álbum (A4a, RF-11, HU-17 a HU-19).

Los archivos van a S3 antes de guardar la fila, y se borran de S3 después de
confirmar el borrado de la fila (D97). Si S3 falla al borrar, la respuesta no
cambia: la limpieza periódica recoge lo que quedó (HU-21).
"""

import logging
import uuid
from collections.abc import Iterable
from dataclasses import dataclass

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.errors import (
    AlbumPermissionDeniedError,
    PhotoNotFoundError,
)
from app.modules.albums.entities.photo import (
    PHOTOS_PAGE_SIZE,
    Photo,
    PhotoDate,
    can_upload_photos,
    check_photo_size,
)
from app.modules.albums.use_cases.owner_access import member_access
from app.modules.albums.use_cases.photo_ports import (
    PhotoGateway,
    PhotoInspector,
    PhotoPage,
    PhotoStorage,
    PhotoView,
    StorageError,
    StoredFile,
)
from app.modules.albums.use_cases.ports import AlbumGateway
from app.shared.entities.clock import Clock
from app.shared.use_cases.ports import UnitOfWork

logger = logging.getLogger(__name__)

THUMBNAIL_TYPE = "image/jpeg"


@dataclass(frozen=True)
class NewPhoto:
    data: bytes
    year: int
    month: int
    day: int | None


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


class UploadPhoto:
    def __init__(
        self,
        albums: AlbumGateway,
        photos: PhotoGateway,
        storage: PhotoStorage,
        inspector: PhotoInspector,
        unit_of_work: UnitOfWork,
        clock: Clock,
    ) -> None:
        self._albums = albums
        self._photos = photos
        self._storage = storage
        self._inspector = inspector
        self._unit_of_work = unit_of_work
        self._clock = clock

    def execute(
        self, user_id: uuid.UUID, album_id: uuid.UUID, new: NewPhoto
    ) -> PhotoView:
        access = member_access(self._albums, album_id, user_id)
        if not can_upload_photos(access.role):
            raise AlbumPermissionDeniedError
        check_photo_size(len(new.data))
        facts = self._inspector.inspect(new.data)
        now = self._clock()
        photo = Photo.create(
            album_id=access.album.id,
            uploaded_by=user_id,
            facts=facts,
            size_bytes=len(new.data),
            taken_on=PhotoDate.of(new.year, new.month, new.day, now.date()),
            now=now,
        )
        self._store(photo, new.data)
        view = self._photos.view(photo.album_id, photo.id)
        if view is None:  # alguien la borró justo después de subirla
            raise PhotoNotFoundError
        return view

    def _store(self, photo: Photo, data: bytes) -> None:
        self._storage.put(photo.file_key, data, photo.photo_type.value)
        self._storage.put(
            photo.thumbnail_key, self._inspector.thumbnail(data), THUMBNAIL_TYPE
        )
        try:
            self._photos.add(photo)
            self._unit_of_work.commit()
        except Exception:
            # Sin fila, los archivos sobran: se borran ya (D97).
            delete_files_quietly(self._storage, photo.keys)
            raise


class ListPhotos:
    def __init__(self, albums: AlbumGateway, photos: PhotoGateway) -> None:
        self._albums = albums
        self._photos = photos

    def execute(
        self, user_id: uuid.UUID, album_id: uuid.UUID, after: uuid.UUID | None
    ) -> PhotoPage:
        access = member_access(self._albums, album_id, user_id)
        items = self._photos.list_of(access.album.id, PHOTOS_PAGE_SIZE + 1, after)
        has_more = len(items) > PHOTOS_PAGE_SIZE
        items = items[:PHOTOS_PAGE_SIZE]
        return PhotoPage(items, items[-1].photo.id if has_more else None)


class GetPhotoFile:
    def __init__(
        self, albums: AlbumGateway, photos: PhotoGateway, storage: PhotoStorage
    ) -> None:
        self._albums = albums
        self._photos = photos
        self._storage = storage

    def execute(
        self,
        user_id: uuid.UUID,
        album_id: uuid.UUID,
        photo_id: uuid.UUID,
        *,
        thumbnail: bool = False,
    ) -> StoredFile:
        access = member_access(self._albums, album_id, user_id)
        photo = find_photo(self._photos, access.album.id, photo_id)
        return self._storage.get(photo.thumbnail_key if thumbnail else photo.file_key)


class DeletePhoto:
    def __init__(
        self,
        albums: AlbumGateway,
        photos: PhotoGateway,
        storage: PhotoStorage,
        unit_of_work: UnitOfWork,
    ) -> None:
        self._albums = albums
        self._photos = photos
        self._storage = storage
        self._unit_of_work = unit_of_work

    def execute(
        self, user_id: uuid.UUID, album_id: uuid.UUID, photo_id: uuid.UUID
    ) -> None:
        access = member_access(self._albums, album_id, user_id)
        if access.role is AlbumRole.VIEWER:
            raise AlbumPermissionDeniedError
        photo = find_photo(self._photos, access.album.id, photo_id)
        if not photo.can_be_deleted_by(user_id, access.role):
            raise AlbumPermissionDeniedError
        self._photos.delete(photo.id)
        self._unit_of_work.commit()
        delete_files_quietly(self._storage, photo.keys)

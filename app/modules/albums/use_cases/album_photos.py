"""Casos de uso de las fotos de un álbum (A4a y A4b, RF-11, RF-18).

HU-17 a HU-19 (subir, ver y borrar), HU-22 y HU-25 (el lugar al subir y
cambiar la fecha y el lugar después) y HU-30 y HU-32 (el orden, A4e).

Los archivos van a S3 antes de guardar la fila, y se borran de S3 después de
confirmar el borrado de la fila (D97). Si S3 falla al borrar, la respuesta no
cambia: la limpieza periódica recoge lo que quedó (HU-21).
"""

import uuid
from dataclasses import dataclass, replace

from app.modules.albums.entities.errors import (
    AlbumPermissionDeniedError,
    InvalidLocationError,
    PhotoNotFoundError,
    PhotoOrderChangedError,
)
from app.modules.albums.entities.photo import (
    PHOTOS_PAGE_SIZE,
    Photo,
    PhotoDate,
    PhotoLocation,
    can_upload_photos,
    check_photo_size,
)
from app.modules.albums.use_cases.description_access import photo_shown_to
from app.modules.albums.use_cases.owner_access import member_access
from app.modules.albums.use_cases.photo_access import (
    delete_files_quietly,
    find_photo,
    photo_to_change,
)
from app.modules.albums.use_cases.photo_ports import (
    PhotoCursor,
    PhotoGateway,
    PhotoInspector,
    PhotoPage,
    PhotoStorage,
    PhotoView,
    StoredFile,
)
from app.modules.albums.use_cases.ports import AlbumAccess, AlbumGateway
from app.shared.entities.clock import Clock
from app.shared.use_cases.ports import UnitOfWork

THUMBNAIL_TYPE = "image/jpeg"


@dataclass(frozen=True)
class LocationParts:
    """El lugar tal como llega; PhotoLocation revisa que esté completo (RN-84)."""

    name: str | None = None
    latitude: float | None = None
    longitude: float | None = None

    def to_location(self) -> PhotoLocation | None:
        return PhotoLocation.from_parts(self.name, self.latitude, self.longitude)


@dataclass(frozen=True)
class NewPhoto:
    data: bytes
    year: int | None
    month: int | None  # sin mes: solo el año (RN-85)
    day: int | None
    location: LocationParts = LocationParts()  # sin partes: sin lugar


@dataclass(frozen=True)
class DateParts:
    """La fecha nueva completa (P4 de A4d): lo que no vino es null."""

    year: int | None
    month: int | None
    day: int | None


@dataclass(frozen=True)
class PhotoChanges:
    """Lo que cambia de una foto (HU-25, P4); lo que no viene queda igual."""

    date: DateParts | None = None
    location_sent: bool = False  # False: el lugar no cambia
    location: LocationParts | None = None  # con location_sent, None lo quita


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
        access = self._uploader_access(user_id, album_id)
        check_photo_size(len(new.data))
        now = self._clock()
        taken_on = PhotoDate.of(new.year, new.month, new.day, now.date())
        facts = self._inspector.inspect(new.data)
        data = self._inspector.clean(new.data)  # sin GPS ni cámara (RN-86)
        photo = Photo.create(
            album_id=access.album.id,
            uploaded_by=user_id,
            facts=facts,
            size_bytes=len(data),
            taken_on=taken_on,
            now=now,
            location=new.location.to_location(),
        )
        self._store(photo, data, user_id)
        view = self._photos.view(photo.album_id, photo.id)
        if view is None:  # alguien la borró justo después de subirla
            raise PhotoNotFoundError
        return view

    def _uploader_access(
        self, user_id: uuid.UUID, album_id: uuid.UUID, *, for_update: bool = False
    ) -> AlbumAccess:
        access = member_access(self._albums, album_id, user_id, for_update=for_update)
        if not can_upload_photos(access.role):
            raise AlbumPermissionDeniedError
        return access

    def _store(self, photo: Photo, data: bytes, user_id: uuid.UUID) -> None:
        self._storage.put(photo.file_key, data, photo.photo_type.value)
        try:
            self._storage.put(
                photo.thumbnail_key, self._inspector.thumbnail(data), THUMBNAIL_TYPE
            )
        except Exception:
            delete_files_quietly(self._storage, [photo.file_key])
            raise
        try:
            # Bloqueado recién aquí, no mientras S3 guarda: la foto toma la
            # última posición sin chocar con otra subida (RN-88).
            self._uploader_access(user_id, photo.album_id, for_update=True)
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
        self, user_id: uuid.UUID, album_id: uuid.UUID, after: PhotoCursor | None
    ) -> PhotoPage:
        access = member_access(self._albums, album_id, user_id)
        album = access.album
        # Sin bloqueo: si alguien guarda un orden justo ahora, esta página ya
        # sale con el nuevo y la siguiente da 409; la app vuelve a empezar.
        version = album.order_version
        if after is not None and after.order_version != version:
            raise PhotoOrderChangedError  # seguir mezclaría dos órdenes (HU-30)
        items = self._photos.list_of(album.id, PHOTOS_PAGE_SIZE + 1, after)
        has_more = len(items) > PHOTOS_PAGE_SIZE
        items = [
            photo_shown_to(view, user_id, access.role)
            for view in items[:PHOTOS_PAGE_SIZE]
        ]
        next_cursor = PhotoCursor.after(items[-1], version) if has_more else None
        return PhotoPage(items, next_cursor)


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
        # Primero el álbum, como ArrangePhotos: borrar la foto de portada también
        # lo cambia, y en el orden contrario se bloquearían entre sí.
        access = member_access(self._albums, album_id, user_id, for_update=True)
        photo = photo_to_change(self._photos, access, user_id, photo_id)
        self._photos.delete(photo.album_id, photo.id)
        self._unit_of_work.commit()
        delete_files_quietly(self._storage, photo.keys)


class UpdatePhoto:
    """Cambia la fecha, el lugar o los dos (HU-25, RN-83, D64).

    `updated_at` lo pone el trigger de la base. Los recuerdos ya generados no
    cambian (RN-58).
    """

    def __init__(
        self,
        albums: AlbumGateway,
        photos: PhotoGateway,
        unit_of_work: UnitOfWork,
        clock: Clock,
    ) -> None:
        self._albums = albums
        self._photos = photos
        self._unit_of_work = unit_of_work
        self._clock = clock

    def execute(
        self,
        user_id: uuid.UUID,
        album_id: uuid.UUID,
        photo_id: uuid.UUID,
        changes: PhotoChanges,
    ) -> PhotoView:
        access = member_access(self._albums, album_id, user_id)
        photo = photo_to_change(self._photos, access, user_id, photo_id)
        updated = replace(
            photo,
            taken_on=self._taken_on(photo, changes.date),
            location=_location(photo, changes),
        )
        if updated != photo:
            self._photos.update(updated)
            self._unit_of_work.commit()
        view = self._photos.view(photo.album_id, photo.id)
        if view is None:  # alguien la borró justo ahora
            raise PhotoNotFoundError
        return photo_shown_to(view, user_id, access.role)

    def _taken_on(self, photo: Photo, parts: DateParts | None) -> PhotoDate:
        if parts is None:
            return photo.taken_on
        today = self._clock().date()
        return PhotoDate.of(parts.year, parts.month, parts.day, today)


def _location(photo: Photo, changes: PhotoChanges) -> PhotoLocation | None:
    if not changes.location_sent:
        return photo.location
    if changes.location is None:
        return None
    location = changes.location.to_location()
    if location is None:  # un objeto sin ninguna parte: a medias (RN-84)
        raise InvalidLocationError
    return location

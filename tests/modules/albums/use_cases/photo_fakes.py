"""Dobles de las fotos (A4a, A4e): base, almacenamiento e inspector en memoria."""

import uuid
from collections.abc import Iterable, Iterator, Sequence
from datetime import datetime
from typing import Protocol

from app.modules.albums.entities.description import Description
from app.modules.albums.entities.errors import UnsupportedPhotoTypeError
from app.modules.albums.entities.photo import ImageFacts, Photo, PhotoType
from app.modules.albums.use_cases.description_ports import DescriptionView
from app.modules.albums.use_cases.member_ports import PeopleDirectory
from app.modules.albums.use_cases.photo_ports import (
    PhotoCursor,
    PhotoUploader,
    PhotoView,
    StorageError,
    StoredFile,
)

# El inspector falso reconoce estos "archivos" por su primer byte.
JPEG = b"J" + b"x" * 99
PNG = b"P" + b"x" * 99
NOT_AN_IMAGE = b"hola, no soy una foto"


class DescriptionSource(Protocol):
    """Lo que FakePhotoGateway usa de FakeDescriptionGateway, como el JOIN."""

    def of_photo(
        self, album_id: uuid.UUID, photo_id: uuid.UUID
    ) -> Description | None: ...

    def view_of(self, description: Description) -> DescriptionView: ...

    def drop_photo(self, photo_id: uuid.UUID) -> None: ...


class FakePhotoGateway:
    """Cumple PhotoGateway."""

    def __init__(self, people: PeopleDirectory) -> None:
        self.photos: dict[uuid.UUID, Photo] = {}
        self.positions: dict[uuid.UUID, int] = {}  # RN-88 (A4e)
        self.cover_keys: set[str] = set()  # portadas subidas (A4a, HU-20)
        self.failing_add = False
        self.updates = 0  # cuántas veces se llamó update (A4b)
        self.descriptions: DescriptionSource | None = None  # sus textos (A5)
        self._people = people

    def add(self, photo: Photo) -> None:
        if self.failing_add:
            raise RuntimeError("la base se cayó")
        used = [self.positions[i] for i in self.ids_of_album(photo.album_id)]
        self.positions[photo.id] = max(used, default=0) + 1
        self.photos[photo.id] = photo

    def find(self, album_id: uuid.UUID, photo_id: uuid.UUID) -> Photo | None:
        photo = self.photos.get(photo_id)
        return photo if photo and photo.album_id == album_id else None

    def view(self, album_id: uuid.UUID, photo_id: uuid.UUID) -> PhotoView | None:
        photo = self.find(album_id, photo_id)
        return self._view(photo) if photo else None

    def list_of(
        self, album_id: uuid.UUID, limit: int, after: PhotoCursor | None
    ) -> list[PhotoView]:
        views = [self._view(self.photos[i]) for i in self.ids_of_album(album_id)]
        views.sort(key=lambda view: view.position)
        if after is not None:
            views = [view for view in views if view.position > after.position]
        return views[:limit]

    def ids_of_album(self, album_id: uuid.UUID) -> list[uuid.UUID]:
        return [p.id for p in self.photos.values() if p.album_id == album_id]

    def arrange(self, album_id: uuid.UUID, photo_ids: Sequence[uuid.UUID]) -> None:
        for place, photo_id in enumerate(photo_ids, start=1):
            assert self.photos[photo_id].album_id == album_id
            self.positions[photo_id] = place

    def update(self, photo: Photo) -> None:
        if self.find(photo.album_id, photo.id):
            self.photos[photo.id] = photo
        self.updates += 1

    def delete(self, album_id: uuid.UUID, photo_id: uuid.UUID) -> None:
        if self.find(album_id, photo_id):
            del self.photos[photo_id]
            if self.descriptions is not None:
                self.descriptions.drop_photo(photo_id)

    def keys_of_album(self, album_id: uuid.UUID) -> list[str]:
        return [
            k for p in self.photos.values() if p.album_id == album_id for k in p.keys
        ]

    def known_keys(self, keys: Sequence[str]) -> set[str]:
        used = {k for p in self.photos.values() for k in p.keys} | self.cover_keys
        return used & set(keys)

    def _view(self, photo: Photo) -> PhotoView:
        person = self._people.get(photo.uploaded_by) if photo.uploaded_by else None
        uploader = (
            PhotoUploader(person.first_name, person.paternal_surname, person.username)
            if person
            else None
        )
        description = None
        if self.descriptions is not None:
            found = self.descriptions.of_photo(photo.album_id, photo.id)
            description = self.descriptions.view_of(found) if found else None
        return PhotoView(photo, uploader, self.positions[photo.id], description)


class FakePhotoStorage:
    """Cumple PhotoStorage; con `failing` simula un S3 caído."""

    def __init__(self) -> None:
        self.files: dict[str, tuple[StoredFile, datetime | None]] = {}
        self.failing = False

    def put(self, key: str, data: bytes, content_type: str) -> None:
        self._check()
        self.files[key] = (StoredFile(data, content_type), None)

    def get(self, key: str) -> StoredFile:
        self._check()
        if key not in self.files:
            raise StorageError(key)
        return self.files[key][0]

    def delete(self, keys: Iterable[str]) -> None:
        self._check()
        for key in keys:
            self.files.pop(key, None)

    def keys_older_than(self, prefix: str, before: datetime) -> Iterator[str]:
        self._check()
        for key, (_, saved_at) in list(self.files.items()):
            if key.startswith(prefix) and saved_at is not None and saved_at < before:
                yield key

    def _check(self) -> None:
        if self.failing:
            raise StorageError("S3 apagado")


CLEANED = b"|limpia"
"""Lo que FakeInspector.clean agrega, para ver que se guardó la versión limpia."""


class FakeInspector:
    """Cumple PhotoInspector sin abrir imágenes de verdad."""

    def inspect(self, data: bytes) -> ImageFacts:
        if data.startswith(b"J"):
            return ImageFacts(PhotoType.JPEG, 800, 600)
        if data.startswith(b"P"):
            return ImageFacts(PhotoType.PNG, 600, 800)
        raise UnsupportedPhotoTypeError

    def thumbnail(self, data: bytes) -> bytes:
        return b"thumb:" + data[:1]

    def clean(self, data: bytes) -> bytes:
        return data + CLEANED

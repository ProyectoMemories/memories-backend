"""Puertos de las fotos (A4a): base de datos, almacenamiento S3 e imágenes."""

import uuid
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from app.modules.albums.entities.photo import ImageFacts, Photo


@dataclass(frozen=True)
class PhotoUploader:
    """Quién subió la foto, sin correo. None en PhotoView si ya no existe."""

    first_name: str
    paternal_surname: str
    username: str


@dataclass(frozen=True)
class PhotoView:
    photo: Photo
    uploader: PhotoUploader | None


@dataclass(frozen=True)
class PhotoPage:
    items: list[PhotoView]
    next_cursor: uuid.UUID | None


@dataclass(frozen=True)
class StoredFile:
    data: bytes
    content_type: str


class StorageError(Exception):
    """El almacenamiento no respondió o rechazó la operación."""


class PhotoGateway(Protocol):
    def add(self, photo: Photo) -> None: ...

    def find(self, album_id: uuid.UUID, photo_id: uuid.UUID) -> Photo | None:
        """La foto, solo si es de ese álbum (D60)."""
        ...

    def view(self, album_id: uuid.UUID, photo_id: uuid.UUID) -> PhotoView | None:
        """La foto con quién la subió."""
        ...

    def list_of(
        self, album_id: uuid.UUID, limit: int, after: uuid.UUID | None
    ) -> list[PhotoView]:
        """Por fecha de la foto, de la más reciente a la más antigua; empate:
        la última subida primero (D98). `after`: la última foto de la página
        anterior."""
        ...

    def delete(self, photo_id: uuid.UUID) -> None:
        """Borra la fila; si era la portada, el álbum queda sin ella (RN-24)."""
        ...

    def keys_of_album(self, album_id: uuid.UUID) -> list[str]:
        """Las claves de archivo y miniatura de todas sus fotos."""
        ...

    def known_keys(self, keys: Sequence[str]) -> set[str]:
        """Cuáles de esas claves siguen en uso: por una foto o una portada."""
        ...


class PhotoStorage(Protocol):
    """Lanza StorageError si el almacenamiento falla."""

    def put(self, key: str, data: bytes, content_type: str) -> None: ...

    def get(self, key: str) -> StoredFile:
        """Lanza StorageError también si la clave no existe."""
        ...

    def delete(self, keys: Iterable[str]) -> None:
        """Borra las que existan; las que no, se ignoran."""
        ...

    def keys_older_than(self, prefix: str, before: datetime) -> Iterator[str]:
        """Las claves bajo `prefix` guardadas antes de `before`."""
        ...


class PhotoInspector(Protocol):
    def inspect(self, data: bytes) -> ImageFacts:
        """El tipo real, el ancho y el alto. Lanza UnsupportedPhotoTypeError si
        no es JPEG, PNG ni WebP (RN-37, RN-39)."""
        ...

    def thumbnail(self, data: bytes) -> bytes:
        """Miniatura JPEG de lado largo 480 px (D98)."""
        ...

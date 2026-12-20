"""Puertos de las fotos (A4a, A4b): base de datos, almacenamiento S3 e imágenes."""

import uuid
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol

from app.modules.albums.entities.album import PhotoOrder
from app.modules.albums.entities.photo import ImageFacts, Photo
from app.shared.entities.errors import ServiceUnavailableError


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
    position: int  # su lugar en "Personalizado" (RN-88)


@dataclass(frozen=True)
class PhotoCursor:
    """Dónde quedó la página anterior (D98) y en qué orden se pidió (D103).

    Lleva los valores de todos los órdenes: cada uno usa los suyos.
    No depende de que esa foto siga existiendo: si alguien la borra, la
    página siguiente igual empieza en el lugar correcto.
    """

    order: PhotoOrder
    taken_on: date
    created_at: datetime
    photo_id: uuid.UUID
    position: int

    @classmethod
    def after(cls, view: PhotoView, order: PhotoOrder) -> "PhotoCursor":
        photo = view.photo
        return cls(
            order, photo.taken_on.value, photo.created_at, photo.id, view.position
        )


@dataclass(frozen=True)
class PhotoPage:
    items: list[PhotoView]
    next_cursor: PhotoCursor | None


@dataclass(frozen=True)
class StoredFile:
    data: bytes
    content_type: str


class StorageError(ServiceUnavailableError):
    """El almacenamiento no respondió o rechazó la operación: 503 (D97).

    `detail` dice qué se intentaba, solo para el log.
    """

    code = "storage_unavailable"
    message = "No pudimos acceder a las fotos. Intenta de nuevo en un momento."

    def __init__(self, detail: str = "") -> None:
        super().__init__()
        self.detail = detail
        if detail:
            self.add_note(detail)


class PhotoGateway(Protocol):
    def add(self, photo: Photo) -> None:
        """La guarda en la última posición del álbum (RN-88). Quien llama
        tiene el álbum bloqueado: así dos subidas no toman la misma."""
        ...

    def find(self, album_id: uuid.UUID, photo_id: uuid.UUID) -> Photo | None:
        """La foto, solo si es de ese álbum (D60)."""
        ...

    def view(self, album_id: uuid.UUID, photo_id: uuid.UUID) -> PhotoView | None:
        """La foto con quién la subió."""
        ...

    def list_of(
        self,
        album_id: uuid.UUID,
        order: PhotoOrder,
        limit: int,
        after: PhotoCursor | None,
    ) -> list[PhotoView]:
        """En el orden pedido (RN-87). En la misma fecha, la última subida
        primero; en `taken_asc`, la primera. `after`: dónde quedó la página
        anterior."""
        ...

    def ids_of_album(self, album_id: uuid.UUID) -> list[uuid.UUID]: ...

    def arrange(self, album_id: uuid.UUID, photo_ids: Sequence[uuid.UUID]) -> None:
        """Les da las posiciones 1, 2, 3… en ese orden (RN-88)."""
        ...

    def update(self, photo: Photo) -> None:
        """Guarda la fecha y el lugar de una foto que ya existe (HU-25)."""
        ...

    def delete(self, album_id: uuid.UUID, photo_id: uuid.UUID) -> None:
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

    def clean(self, data: bytes) -> bytes:
        """La misma foto, derecha y sin datos de la cámara (RN-86): sin EXIF
        ni XMP, con su perfil de color. Lanza PhotoTooLargeError si al
        guardarla limpia no cabe en el límite."""
        ...

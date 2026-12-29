"""Puertos de las páginas del recuerdo: dónde se guardan (S3) y quién las
arma (Pillow). No saben de recuerdos ni de álbumes."""

from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from app.shared.entities.errors import ServiceUnavailableError


@dataclass(frozen=True)
class StoredPage:
    data: bytes
    content_type: str


class PageStorageError(ServiceUnavailableError):
    code = "storage_unavailable"
    message = "No pudimos guardar ni leer el recuerdo. Vuelve a intentarlo."

    def __init__(self, detail: str = "") -> None:
        # El detalle va al log, nunca a la respuesta.
        self.detail = detail
        super().__init__()


class PageStorage(Protocol):
    """S3 de las páginas, bajo `memories/` (design §4)."""

    def put(self, key: str, data: bytes) -> None: ...

    def get(self, key: str) -> StoredPage: ...

    def delete(self, keys: Iterable[str]) -> None: ...

    def keys_older_than(self, prefix: str, before: datetime) -> Iterator[str]: ...


@dataclass(frozen=True)
class PagePhoto:
    data: bytes  # el original guardado (sin EXIF, RN-86)


@dataclass(frozen=True)
class PageContent:
    """Lo que va en un elemento del libro o en una celda del collage."""

    photo: PagePhoto | None
    text: str | None


@dataclass(frozen=True)
class BookEntry:
    """Una foto del libro con sus textos debajo, o un texto suelto si el
    libro no tiene fotos (RN-95)."""

    photo: PagePhoto | None
    texts: tuple[str, ...]


@dataclass(frozen=True)
class RenderedPage:
    image: bytes  # JPEG de 1440 × 1800 (P2)
    thumbnail: bytes  # JPEG de 480 px de ancho


class UnreadablePhotoError(Exception):
    """Una foto guardada no se pudo abrir para armar la página. Nunca llega a
    HTTP: el recuerdo queda fallido."""


class PageRenderer(Protocol):
    """Lanza UnreadablePhotoError si una foto no se puede abrir."""

    def collage(self, photos: Sequence[PagePhoto]) -> RenderedPage: ...

    def book(self, entries: Sequence[BookEntry]) -> list[RenderedPage]:
        """Una página por entrada; los textos que no caben siguen en otra
        (RN-95)."""
        ...

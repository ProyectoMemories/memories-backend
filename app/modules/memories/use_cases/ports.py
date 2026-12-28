"""Puertos de memories: lo que los casos de uso necesitan del exterior.

Los implementan los adaptadores (gateways y services) y, para AlbumContent,
la composición, que envuelve el caso de uso MemorySources de albums
(design §4). Ningún puerto conoce albums.
"""

import uuid
from collections.abc import Collection, Iterable, Iterator, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from app.modules.memories.entities.memory import MemberRole, Memory, MemoryItem
from app.shared.entities.errors import ServiceUnavailableError


@dataclass(frozen=True)
class MemoryCreator:
    first_name: str
    paternal_surname: str
    username: str


@dataclass(frozen=True)
class MemoryView:
    memory: Memory
    creator: MemoryCreator | None  # None: cuenta eliminada (RN-15)


@dataclass(frozen=True)
class MemoryCursor:
    """Dónde sigue la lista: del más reciente al más antiguo (P6)."""

    generated_at: datetime
    id: uuid.UUID

    @classmethod
    def after(cls, view: MemoryView) -> "MemoryCursor":
        return cls(view.memory.generated_at, view.memory.id)


@dataclass(frozen=True)
class MemoryPage:
    items: list[MemoryView]
    next_cursor: MemoryCursor | None


class MemoryGateway(Protocol):
    def add(self, memory: Memory, items: Sequence[MemoryItem]) -> None: ...

    def find(self, album_id: uuid.UUID, memory_id: uuid.UUID) -> Memory | None:
        """Solo si es de ese álbum (D60)."""
        ...

    def view(self, album_id: uuid.UUID, memory_id: uuid.UUID) -> MemoryView | None: ...

    def list_of(
        self, album_id: uuid.UUID, limit: int, cursor: MemoryCursor | None
    ) -> list[MemoryView]: ...

    def count_by_creator(self, creator_id: uuid.UUID) -> int:
        """Bloquea hasta el final de la transacción: dos recuerdos a la vez de
        la misma persona no se pasan del tope (RN-59)."""
        ...

    def count_in_album(self, album_id: uuid.UUID) -> int:
        """Los que no fallaron, para `memory_count` del álbum (P6)."""
        ...

    def items_of(self, memory_id: uuid.UUID) -> list[MemoryItem]:
        """En su orden (D37)."""
        ...

    def mark_ready(
        self, memory_id: uuid.UUID, page_keys: Sequence[str], now: datetime
    ) -> bool:
        """Guarda las páginas en orden y pasa a "listo", en la misma
        transacción. False si ya no está generándose (lo borraron)."""
        ...

    def mark_failed(self, memory_id: uuid.UUID) -> None: ...

    def page_key(
        self, album_id: uuid.UUID, memory_id: uuid.UUID, position: int
    ) -> str | None: ...

    def page_keys_of(self, memory_id: uuid.UUID) -> list[str]: ...

    def delete(self, album_id: uuid.UUID, memory_id: uuid.UUID) -> None: ...

    def known_keys(self, keys: Sequence[str]) -> set[str]:
        """Cuáles de [keys] son de una página guardada (para la limpieza)."""
        ...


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
class RenderedPage:
    image: bytes  # JPEG de 1440 × 1800 (P2)
    thumbnail: bytes  # JPEG de 480 px de ancho


class UnreadablePhotoError(Exception):
    """Una foto guardada no se pudo abrir para armar la página. Nunca llega a
    HTTP: el recuerdo queda fallido."""


class PageRenderer(Protocol):
    """Lanza UnreadablePhotoError si una foto no se puede abrir."""

    def collage(self, photos: Sequence[PagePhoto]) -> RenderedPage: ...

    def book(self, contents: Sequence[PageContent]) -> list[RenderedPage]:
        """Una página por elemento; un texto que no cabe sigue en otra (RN-92)."""
        ...


@dataclass(frozen=True)
class ContentPhoto:
    id: uuid.UUID
    file_key: str
    description_id: uuid.UUID | None
    description_text: str | None


@dataclass(frozen=True)
class ContentText:
    id: uuid.UUID
    text: str


@dataclass(frozen=True)
class AlbumContentFound:
    photos: dict[uuid.UUID, ContentPhoto]
    texts: dict[uuid.UUID, ContentText]


class AlbumContent(Protocol):
    """Lo único que memories sabe de un álbum (design §4)."""

    def role(self, album_id: uuid.UUID, user_id: uuid.UUID) -> MemberRole:
        """Sin acceso, un error 404 (D60)."""
        ...

    def find(
        self,
        album_id: uuid.UUID,
        photo_ids: Collection[uuid.UUID],
        description_ids: Collection[uuid.UUID],
    ) -> AlbumContentFound: ...

    def photo_file(self, file_key: str) -> bytes: ...

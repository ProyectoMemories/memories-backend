"""Recuerdos (RF-08, RF-12): fotos y textos de un álbum, en orden, guardados
como un archivo que ya no cambia (D19, D33, D34, D37).

Reglas: RN-31 (tope de fotos), RN-33 (quién genera y quién borra), RN-36
(título), RN-56 (elementos), RN-57 (collage o libro) y RN-58 (inmutable).
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from app.modules.memories.entities.errors import InvalidMemoryError
from app.shared.entities.ids import new_id

MAX_TITLE_LENGTH = 100  # RN-36, D39
MEMORIES_PAGE_SIZE = 30  # P6 de M1, como las fotos y los textos
PAGES_PREFIX = "memories/"  # fuera de albums/: allí la limpieza de fotos las borraría
THUMBNAIL_SUFFIX = "-thumb"


def page_file_key(memory_id: uuid.UUID, page_id: uuid.UUID) -> str:
    """Clave en S3 de una página (D108). Nunca se reusa."""
    return f"{PAGES_PREFIX}{memory_id}/{page_id}"


def thumbnail_key(file_key: str) -> str:
    return f"{file_key}{THUMBNAIL_SUFFIX}"


class MemberRole(StrEnum):
    """El rol en el álbum, como lo dice albums (RN-05)."""

    OWNER = "owner"
    EDITOR = "editor"
    VIEWER = "viewer"


class MemoryOutput(StrEnum):
    COLLAGE = "collage"  # solo fotos: una imagen
    BOOK = "book"  # con textos: una página por elemento


class MemoryStatus(StrEnum):
    GENERATING = "generating"
    READY = "ready"
    FAILED = "failed"


class ItemKind(StrEnum):
    PHOTO = "photo"
    DESCRIPTION = "description"
    PHOTO_WITH_DESCRIPTION = "photo_with_description"


def can_generate(role: MemberRole) -> bool:
    """Generan el dueño y los editores (RN-33)."""
    return role in (MemberRole.OWNER, MemberRole.EDITOR)


def memory_title(raw: str) -> str:
    """El título sin los espacios de los bordes, de 1 a 100 caracteres."""
    title = raw.strip()
    if not 1 <= len(title) <= MAX_TITLE_LENGTH:
        raise InvalidMemoryError("Ponle un título de hasta 100 caracteres.")
    return title


@dataclass(frozen=True)
class ItemChoice:
    """Lo que la persona eligió: una foto (con su texto o sin él) o un texto
    suelto (RN-56)."""

    photo_id: uuid.UUID | None = None
    description_id: uuid.UUID | None = None
    with_description: bool = False


def check_choices(choices: Sequence[ItemChoice], max_photos: int) -> None:
    """Al menos un elemento, cada uno de un solo tipo, sin repetir y con hasta
    [max_photos] fotos (RN-31, RN-56)."""
    if not choices:
        raise InvalidMemoryError("Elige al menos una foto o un texto.")
    if any((c.photo_id is None) == (c.description_id is None) for c in choices):
        raise InvalidMemoryError("Cada elemento es una foto o un texto.")
    if any(c.with_description and c.photo_id is None for c in choices):
        raise InvalidMemoryError("Solo una foto puede llevar su texto.")
    photos = [c.photo_id for c in choices if c.photo_id is not None]
    texts = [c.description_id for c in choices if c.description_id is not None]
    if len(set(photos)) < len(photos) or len(set(texts)) < len(texts):
        raise InvalidMemoryError("Cada foto o texto va una sola vez.")
    if len(photos) > max_photos:
        raise InvalidMemoryError(f"Elige hasta {max_photos} fotos.")


@dataclass(frozen=True)
class MemoryItem:
    """Un elemento guardado, en su posición (1, 2, 3…; D37)."""

    position: int
    kind: ItemKind
    photo_id: uuid.UUID | None
    description_id: uuid.UUID | None

    @property
    def has_photo(self) -> bool:
        return self.kind is not ItemKind.DESCRIPTION

    @property
    def has_text(self) -> bool:
        return self.kind is not ItemKind.PHOTO


def output_type_for(items: Sequence[MemoryItem]) -> MemoryOutput:
    """Collage si son solo fotos; libro si hay algún texto (RN-57, D34)."""
    if any(item.has_text for item in items):
        return MemoryOutput.BOOK
    return MemoryOutput.COLLAGE


@dataclass(frozen=True)
class Memory:
    id: uuid.UUID
    album_id: uuid.UUID
    creator_id: uuid.UUID | None  # None: la cuenta ya no existe (RN-15)
    title: str
    output_type: MemoryOutput
    status: MemoryStatus
    generated_at: datetime
    photo_count: int
    text_count: int
    page_count: int = 0

    @classmethod
    def generate(
        cls,
        *,
        album_id: uuid.UUID,
        creator_id: uuid.UUID,
        title: str,
        items: Sequence[MemoryItem],
        now: datetime,
    ) -> "Memory":
        return cls(
            id=new_id(),
            album_id=album_id,
            creator_id=creator_id,
            title=memory_title(title),
            output_type=output_type_for(items),
            status=MemoryStatus.GENERATING,
            generated_at=now,
            photo_count=sum(item.has_photo for item in items),
            text_count=sum(item.has_text for item in items),
        )

    def shown_status(self, now: datetime, timeout: timedelta) -> MemoryStatus:
        """Si la API se reinició mientras generaba, el recuerdo se queda
        "generándose": pasado [timeout] se muestra como fallido (P1 de M1)."""
        if self.status is MemoryStatus.GENERATING and now - self.generated_at > timeout:
            return MemoryStatus.FAILED
        return self.status

    def can_be_deleted_by(self, user_id: uuid.UUID, role: MemberRole) -> bool:
        """El dueño borra todos; un editor, los suyos (RN-33). Sin creador,
        solo el dueño (RN-15)."""
        if role is MemberRole.OWNER:
            return True
        return role is MemberRole.EDITOR and self.creator_id == user_id

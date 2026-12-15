"""Fotos del álbum (RF-11, A4a).

Reglas: RN-37 a RN-39 (formato y tamaño), RN-54 (quién borra), RN-55, RN-62 y
RN-81 (la fecha y si se conoce el día). El tipo real lo revisa la API con el
contenido del archivo, no con lo que dice el cliente (D98).
"""

import calendar
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.errors import (
    InvalidPhotoDateError,
    PhotoTooLargeError,
)
from app.shared.entities.ids import new_id

MAX_PHOTO_BYTES = 5 * 1024 * 1024  # RN-38
PHOTOS_PAGE_SIZE = 30  # D98 (P4)


class PhotoType(StrEnum):
    """Tipos aceptados (RN-37), con su tipo MIME."""

    JPEG = "image/jpeg"
    PNG = "image/png"
    WEBP = "image/webp"


def check_photo_size(size_bytes: int) -> None:
    if size_bytes > MAX_PHOTO_BYTES:
        raise PhotoTooLargeError


@dataclass(frozen=True)
class PhotoDate:
    """Mes y año obligatorios, día opcional (RN-55).

    Sin día se guarda el día 1 y `day_known` queda en False (RN-62, RN-81).
    """

    value: date
    day_known: bool

    @classmethod
    def of(cls, year: int, month: int, day: int | None, today: date) -> "PhotoDate":
        if not 1 <= month <= 12 or not 1 <= year <= today.year:
            raise InvalidPhotoDateError
        if day is not None and not 1 <= day <= calendar.monthrange(year, month)[1]:
            raise InvalidPhotoDateError
        value = date(year, month, day or 1)
        if value > today:
            raise InvalidPhotoDateError
        return cls(value, day_known=day is not None)


@dataclass(frozen=True)
class ImageFacts:
    """Lo que la API sabe de una imagen después de abrirla."""

    photo_type: PhotoType
    width_px: int
    height_px: int


@dataclass(frozen=True)
class Photo:
    id: uuid.UUID
    album_id: uuid.UUID
    uploaded_by: uuid.UUID | None  # None: la cuenta ya no existe (RN-15)
    file_key: str
    thumbnail_key: str
    photo_type: PhotoType
    size_bytes: int
    width_px: int
    height_px: int
    taken_on: PhotoDate
    created_at: datetime

    @classmethod
    def create(
        cls,
        *,
        album_id: uuid.UUID,
        uploaded_by: uuid.UUID,
        facts: ImageFacts,
        size_bytes: int,
        taken_on: PhotoDate,
        now: datetime,
    ) -> "Photo":
        check_photo_size(size_bytes)
        photo_id = new_id()
        prefix = f"albums/{album_id}/photos/{photo_id}"
        return cls(
            id=photo_id,
            album_id=album_id,
            uploaded_by=uploaded_by,
            file_key=prefix,
            thumbnail_key=f"{prefix}-thumb.jpg",
            photo_type=facts.photo_type,
            size_bytes=size_bytes,
            width_px=facts.width_px,
            height_px=facts.height_px,
            taken_on=taken_on,
            created_at=now,
        )

    @property
    def keys(self) -> tuple[str, str]:
        return (self.file_key, self.thumbnail_key)

    def can_be_deleted_by(self, user_id: uuid.UUID, role: AlbumRole) -> bool:
        """El dueño borra todo; un editor, solo lo suyo (RN-54)."""
        if role is AlbumRole.OWNER:
            return True
        return role is AlbumRole.EDITOR and self.uploaded_by == user_id


def can_upload_photos(role: AlbumRole) -> bool:
    """Suben fotos el dueño y los editores (RN-05)."""
    return role in (AlbumRole.OWNER, AlbumRole.EDITOR)


def cover_upload_key(album_id: uuid.UUID) -> str:
    """Clave nueva para una portada subida (RN-23, D98): nunca se reusa."""
    return f"albums/{album_id}/cover/{new_id()}"

"""Fotos del álbum (RF-11, A4a).

Reglas: RN-37 a RN-39 (formato y tamaño), RN-54 y RN-83 (quién borra y quién
cambia), RN-55, RN-62 y RN-85 (la fecha y su nivel), RN-35 y RN-84
(el lugar, A4b). El tipo real lo revisa la API con el
contenido del archivo, no con lo que dice el cliente (D98).
"""

import calendar
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_EVEN, Decimal
from enum import StrEnum

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.errors import (
    InvalidLocationError,
    InvalidPhotoDateError,
    PhotoTooLargeError,
)
from app.shared.entities.ids import new_id

MAX_PHOTO_BYTES = 5 * 1024 * 1024  # RN-38
PHOTOS_PAGE_SIZE = 30  # D98 (P4)
MAX_LOCATION_NAME_LENGTH = 150  # RN-84 (D99, P5)
_COORDINATE_STEP = Decimal("0.000001")  # 6 decimales, unos 10 cm (numeric(9,6))


class PhotoType(StrEnum):
    """Tipos aceptados (RN-37), con su tipo MIME."""

    JPEG = "image/jpeg"
    PNG = "image/png"
    WEBP = "image/webp"


def check_photo_size(size_bytes: int) -> None:
    if size_bytes > MAX_PHOTO_BYTES:
        raise PhotoTooLargeError


MIN_PHOTO_YEAR = 1900  # P2 de A4d: como la rueda de la app


class DatePrecision(StrEnum):
    """Lo que la persona dio de la fecha (RN-85): el año siempre (D102)."""

    YEAR = "year"
    MONTH = "month"
    DAY = "day"


@dataclass(frozen=True)
class PhotoDate:
    """Año obligatorio; mes y día opcionales (RN-85, D102).

    Se guarda una sola fecha (RN-62): con solo el año, el 1 de enero; con mes
    y año, el día 1. `precision` dice qué mostrar.
    """

    value: date
    precision: DatePrecision

    @classmethod
    def of(
        cls, year: int | None, month: int | None, day: int | None, today: date
    ) -> "PhotoDate":
        if year is None or not MIN_PHOTO_YEAR <= year <= today.year:
            raise InvalidPhotoDateError
        if month is None:
            if day is not None:
                raise InvalidPhotoDateError
            return cls(date(year, 1, 1), DatePrecision.YEAR)
        if not 1 <= month <= 12:
            raise InvalidPhotoDateError
        if day is not None and not 1 <= day <= calendar.monthrange(year, month)[1]:
            raise InvalidPhotoDateError
        value = date(year, month, day or 1)
        if value > today:
            raise InvalidPhotoDateError
        precision = DatePrecision.MONTH if day is None else DatePrecision.DAY
        return cls(value, precision)


def coordinate(value: float | Decimal, limit: int) -> Decimal:
    """Latitud (limit 90) o longitud (limit 180) con 6 decimales (RN-84)."""
    exact = Decimal(str(value))
    if not exact.is_finite():
        raise InvalidLocationError
    rounded = exact.quantize(_COORDINATE_STEP, ROUND_HALF_EVEN)
    if abs(rounded) > limit:
        raise InvalidLocationError
    return rounded


@dataclass(frozen=True)
class PhotoLocation:
    """Nombre, latitud y longitud, siempre juntos (RN-35, RN-84)."""

    name: str
    latitude: Decimal
    longitude: Decimal

    @classmethod
    def of(
        cls, name: str, latitude: float | Decimal, longitude: float | Decimal
    ) -> "PhotoLocation":
        name = name.strip()
        if not 1 <= len(name) <= MAX_LOCATION_NAME_LENGTH:
            raise InvalidLocationError
        return cls(name, coordinate(latitude, 90), coordinate(longitude, 180))

    @classmethod
    def from_parts(
        cls,
        name: str | None,
        latitude: float | Decimal | None,
        longitude: float | Decimal | None,
    ) -> "PhotoLocation | None":
        """Los tres o ninguno: un lugar a medias se rechaza (RN-84)."""
        parts = (name, latitude, longitude)
        if all(part is None for part in parts):
            return None
        if name is None or latitude is None or longitude is None:
            raise InvalidLocationError
        return cls.of(name, latitude, longitude)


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
    location: PhotoLocation | None = None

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
        location: PhotoLocation | None = None,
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
            location=location,
        )

    @property
    def keys(self) -> tuple[str, str]:
        return (self.file_key, self.thumbnail_key)

    def can_be_changed_by(self, user_id: uuid.UUID, role: AlbumRole) -> bool:
        """El dueño borra o cambia todo; un editor, solo lo suyo (RN-54, RN-83).

        Las fotos de una cuenta eliminada (`uploaded_by` None) solo las toca el
        dueño (RN-15).
        """
        if role is AlbumRole.OWNER:
            return True
        return role is AlbumRole.EDITOR and self.uploaded_by == user_id


def can_upload_photos(role: AlbumRole) -> bool:
    """Suben fotos el dueño y los editores (RN-05)."""
    return role in (AlbumRole.OWNER, AlbumRole.EDITOR)


def cover_upload_key(album_id: uuid.UUID) -> str:
    """Clave nueva para una portada subida (RN-23, D98): nunca se reusa."""
    return f"albums/{album_id}/cover/{new_id()}"

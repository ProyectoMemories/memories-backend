"""Entidad Album (RF-06): nombre, categoría, descripción y fecha.

Reglas: RN-20 (campos), RN-22 y RN-63 (una categoría base o una
personalizada, nunca las dos), RN-25 (fecha única o rango), RN-36 y D39
(largos). La portada (RN-23, RN-24) es una foto del álbum o una imagen subida
(A4a, D98). El orden de sus fotos es del álbum: todos ven el mismo (RN-87).
"""

import uuid
from dataclasses import dataclass, replace
from datetime import date, datetime
from enum import StrEnum

from app.modules.albums.entities.errors import InvalidAlbumError
from app.shared.entities.ids import new_id

NAME_MAX = 100
CUSTOM_CATEGORY_MAX = 50
DESCRIPTION_MAX = 500


class BaseCategory(StrEnum):
    """Las 8 categorías base (RN-22). La app muestra el texto en español."""

    FAMILY = "family"
    FRIENDS = "friends"
    PARTNER = "partner"
    TRAVEL = "travel"
    CELEBRATIONS = "celebrations"
    STUDIES = "studies"
    WORK = "work"
    PERSONAL = "personal"


class AlbumRole(StrEnum):
    """Rol de una cuenta en un álbum (RN-03)."""

    OWNER = "owner"
    EDITOR = "editor"
    VIEWER = "viewer"


class PhotoOrder(StrEnum):
    """En qué orden se ven las fotos del álbum (RN-87, D103)."""

    TAKEN_DESC = "taken_desc"
    TAKEN_ASC = "taken_asc"
    UPLOADED_DESC = "uploaded_desc"
    CUSTOM = "custom"


@dataclass(frozen=True)
class Category:
    """Una base o una personalizada que existe solo en su álbum (RN-63)."""

    base: BaseCategory | None = None
    custom: str | None = None

    @classmethod
    def of_base(cls, base: BaseCategory) -> "Category":
        return cls(base=base)

    @classmethod
    def of_custom(cls, custom: str) -> "Category":
        text = custom.strip()
        if not 1 <= len(text) <= CUSTOM_CATEGORY_MAX:
            raise InvalidAlbumError(
                "invalid_album_category",
                f"La categoría debe tener de 1 a {CUSTOM_CATEGORY_MAX} caracteres.",
            )
        return cls(custom=text)

    def __post_init__(self) -> None:
        if (self.base is None) == (self.custom is None):
            raise InvalidAlbumError(
                "invalid_album_category",
                "Elige una categoría base o escribe una propia, no las dos.",
            )


@dataclass(frozen=True)
class AlbumDates:
    """Fecha única (solo inicio) o rango (RN-25). Sin fecha: los dos en None."""

    start: date | None = None
    end: date | None = None

    @classmethod
    def of(cls, start: date | None, end: date | None) -> "AlbumDates":
        if end is not None and start is None:
            raise InvalidAlbumError(
                "invalid_album_dates", "Una fecha de fin necesita fecha de inicio."
            )
        if start is not None and end is not None and end < start:
            raise InvalidAlbumError(
                "invalid_album_dates",
                "La fecha de fin no puede ser anterior a la de inicio.",
            )
        # Inicio y fin el mismo día es una fecha única.
        return cls(start, None if end == start else end)


@dataclass(frozen=True)
class AlbumCover:
    """Una foto del álbum o una imagen subida, nunca las dos
    (ck_album_one_cover, RN-23)."""

    photo_id: uuid.UUID | None = None
    upload_key: str | None = None

    def __post_init__(self) -> None:
        if (self.photo_id is None) == (self.upload_key is None):
            raise ValueError("la portada es una foto o una imagen subida")


@dataclass(frozen=True)
class Album:
    id: uuid.UUID
    owner_id: uuid.UUID
    name: str
    category: Category
    description: str | None
    dates: AlbumDates
    created_at: datetime
    updated_at: datetime
    cover: AlbumCover | None = None
    photo_order: PhotoOrder = PhotoOrder.TAKEN_DESC

    @classmethod
    def create(
        cls,
        *,
        owner_id: uuid.UUID,
        name: str,
        category: Category,
        description: str | None,
        dates: AlbumDates,
        now: datetime,
    ) -> "Album":
        return cls(
            id=new_id(),
            owner_id=owner_id,
            name=_clean_name(name),
            category=category,
            description=_clean_description(description),
            dates=dates,
            created_at=now,
            updated_at=now,
        )

    def edit(
        self,
        *,
        name: str,
        category: Category,
        description: str | None,
        dates: AlbumDates,
    ) -> "Album":
        """Copia con los datos nuevos, con las mismas reglas que al crear."""
        return replace(
            self,
            name=_clean_name(name),
            category=category,
            description=_clean_description(description),
            dates=dates,
        )

    def change_photo_order(self, order: PhotoOrder) -> "Album":
        return replace(self, photo_order=order)


def _clean_name(name: str) -> str:
    # Sin espacios a los lados: así el índice lower(name) compara bien (RN-21).
    text = name.strip()
    if not 1 <= len(text) <= NAME_MAX:
        raise InvalidAlbumError(
            "invalid_album_name", f"El nombre debe tener de 1 a {NAME_MAX} caracteres."
        )
    return text


def _clean_description(description: str | None) -> str | None:
    if description is None or not description.strip():
        return None
    if len(description) > DESCRIPTION_MAX:
        raise InvalidAlbumError(
            "invalid_album_description",
            f"La descripción puede tener hasta {DESCRIPTION_MAX} caracteres.",
        )
    return description

"""Puertos de las descripciones (A5, RF-10)."""

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from app.modules.albums.entities.description import Description


@dataclass(frozen=True)
class DescriptionAuthor:
    """Quién la escribió: nombre y @usuario, sin correo (RN-78)."""

    first_name: str
    paternal_surname: str
    username: str


@dataclass(frozen=True)
class DescriptionView:
    """Una descripción con su autor (None: cuenta eliminada, RN-15).

    `can_change` y `can_delete` los pone el caso de uso según quién pide; el
    gateway los deja en False.
    """

    description: Description
    author: DescriptionAuthor | None
    can_change: bool = False
    can_delete: bool = False


@dataclass(frozen=True)
class DescriptionCursor:
    """Dónde quedó la página anterior: de la más reciente a la más antigua."""

    created_at: datetime
    id: uuid.UUID

    @classmethod
    def after(cls, view: DescriptionView) -> "DescriptionCursor":
        return cls(view.description.created_at, view.description.id)


@dataclass(frozen=True)
class DescriptionPage:
    items: list[DescriptionView]
    next_cursor: DescriptionCursor | None


class DescriptionGateway(Protocol):
    """Toda lectura filtra por el álbum (D60)."""

    def add(self, description: Description) -> None: ...

    def find(
        self, album_id: uuid.UUID, description_id: uuid.UUID
    ) -> Description | None: ...

    def of_photo(self, album_id: uuid.UUID, photo_id: uuid.UUID) -> Description | None:
        """La descripción de esa foto, si tiene."""
        ...

    def view(
        self, album_id: uuid.UUID, description_id: uuid.UUID
    ) -> DescriptionView | None: ...

    def list_standalone(
        self, album_id: uuid.UUID, limit: int, after: DescriptionCursor | None
    ) -> list[DescriptionView]:
        """Las sueltas, de la más reciente a la más antigua (P3 de A5)."""
        ...

    def count_standalone(self, album_id: uuid.UUID) -> int: ...

    def put_on_photo(self, description: Description) -> None:
        """Crea la de la foto o reemplaza su texto y autor, sin chocar con
        otro pedido a la vez (uq_description_photo)."""
        ...

    def change_text(self, description: Description) -> None: ...

    def delete(self, album_id: uuid.UUID, description_id: uuid.UUID) -> None: ...

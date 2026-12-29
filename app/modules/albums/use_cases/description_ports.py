"""Puertos de las descripciones (A5, RF-10)."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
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
    position: int | None = None  # su lugar entre los sueltos (RN-94)


@dataclass(frozen=True)
class DescriptionCursor:
    """Dónde quedó la página anterior y con qué orden se pidió (Pt3 de A5b),
    como el de las fotos: no depende de que ese texto siga existiendo."""

    order_version: int
    position: int

    @classmethod
    def after(cls, view: DescriptionView, order_version: int) -> "DescriptionCursor":
        if view.position is None:
            raise ValueError("solo los textos sueltos tienen lugar")
        return cls(order_version, view.position)


@dataclass(frozen=True)
class DescriptionPage:
    items: list[DescriptionView]
    next_cursor: DescriptionCursor | None


class DescriptionGateway(Protocol):
    """Toda lectura filtra por el álbum (D60)."""

    def add(self, description: Description) -> None:
        """Un texto suelto va al final (RN-94); el de una foto, sin lugar."""
        ...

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
        """Las sueltas, en el orden del álbum (RN-94, Pt2 de A5b)."""
        ...

    def standalone_ids(self, album_id: uuid.UUID) -> list[uuid.UUID]: ...

    def arrange(
        self, album_id: uuid.UUID, description_ids: Sequence[uuid.UUID]
    ) -> None:
        """Pone los textos sueltos del 1 al N en ese orden (Pt4 de A5b)."""
        ...

    def count_standalone(self, album_id: uuid.UUID) -> int: ...

    def put_on_photo(self, description: Description) -> None:
        """Crea la de la foto o reemplaza su texto y autor, sin chocar con
        otro pedido a la vez (uq_description_photo)."""
        ...

    def change_text(self, description: Description) -> None: ...

    def delete(self, album_id: uuid.UUID, description_id: uuid.UUID) -> None: ...

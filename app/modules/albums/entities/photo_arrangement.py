"""Ordenar las fotos a mano: quién puede y qué listas valen (RN-88, D103)."""

import uuid
from collections.abc import Collection, Sequence

from app.modules.albums.entities.album import AlbumRole, PhotoOrder
from app.modules.albums.entities.errors import (
    InvalidPhotoOrderError,
    PhotoOrderOutdatedError,
)


def can_arrange_photos(role: AlbumRole, order: PhotoOrder) -> bool:
    """El dueño siempre. Un editor, solo si el dueño ya eligió
    "Personalizado": el modo del álbum lo decide el dueño (RN-87)."""
    if role is AlbumRole.OWNER:
        return True
    return role is AlbumRole.EDITOR and order is PhotoOrder.CUSTOM


def check_arrangement(
    current: Collection[uuid.UUID], wanted: Sequence[uuid.UUID]
) -> None:
    """El orden nuevo trae cada foto del álbum una vez, ni más ni menos.

    Una foto recién borrada y una de otro álbum se ven igual desde aquí: las
    dos son "las fotos cambiaron".
    """
    unique = set(wanted)
    if len(unique) != len(wanted):
        raise InvalidPhotoOrderError
    if unique != set(current):
        raise PhotoOrderOutdatedError

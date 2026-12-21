"""Ordenar las fotos: quién puede y qué listas valen (RN-88, D104)."""

import uuid
from collections.abc import Collection, Sequence

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.errors import (
    InvalidPhotoOrderError,
    PhotoOrderOutdatedError,
)


def can_arrange_photos(role: AlbumRole) -> bool:
    """El dueño y los editores, con las mismas condiciones (D104)."""
    return role in (AlbumRole.OWNER, AlbumRole.EDITOR)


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

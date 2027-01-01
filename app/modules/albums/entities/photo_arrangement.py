"""Ordenar las fotos y los textos sueltos: quién puede y qué listas valen
(RN-88, D104; RN-94, D109)."""

import uuid
from collections.abc import Collection, Sequence

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.errors import (
    InvalidPhotoOrderError,
    InvalidTextOrderError,
    PhotoOrderOutdatedError,
    TextOrderOutdatedError,
)


def can_arrange_photos(role: AlbumRole) -> bool:
    """El dueño y los editores, con las mismas condiciones (D104). Lo mismo
    para los textos sueltos (RN-94)."""
    return role in (AlbumRole.OWNER, AlbumRole.EDITOR)


def check_arrangement(
    current: Collection[uuid.UUID], wanted: Sequence[uuid.UUID]
) -> None:
    """El orden nuevo trae cada foto del álbum una vez, ni más ni menos.

    Una foto recién borrada y una de otro álbum se ven igual desde aquí: las
    dos son "las fotos cambiaron".
    """
    _check(current, wanted, InvalidPhotoOrderError, PhotoOrderOutdatedError)


def check_text_arrangement(
    current: Collection[uuid.UUID], wanted: Sequence[uuid.UUID]
) -> None:
    """Lo mismo con los textos sueltos (Pt4 de A5b): uno de otro álbum o de
    una foto también es "los textos cambiaron"."""
    _check(current, wanted, InvalidTextOrderError, TextOrderOutdatedError)


def _check(
    current: Collection[uuid.UUID],
    wanted: Sequence[uuid.UUID],
    repeated: type[Exception],
    outdated: type[Exception],
) -> None:
    unique = set(wanted)
    if len(unique) != len(wanted):
        raise repeated
    if unique != set(current):
        raise outdated

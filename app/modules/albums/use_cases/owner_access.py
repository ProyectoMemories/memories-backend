"""Acceso del dueño: lo que exigen editar y borrar un álbum (RN-05, D60, D93)."""

import uuid

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.errors import (
    AlbumNotFoundError,
    AlbumPermissionDeniedError,
)
from app.modules.albums.use_cases.ports import AlbumAccess, AlbumGateway


def owner_access(
    albums: AlbumGateway,
    album_id: uuid.UUID,
    user_id: uuid.UUID,
    *,
    for_update: bool = True,
) -> AlbumAccess:
    """El álbum, si quien pide es su dueño. Bloqueado, salvo para solo leer.

    Sin acceso: 404, sin decir si existe (D60). Miembro sin ese permiso: 403,
    porque ya sabe que existe (D93).
    """
    access = albums.find_for_user(album_id, user_id, for_update=for_update)
    if access is None:
        raise AlbumNotFoundError
    if access.role is not AlbumRole.OWNER:
        raise AlbumPermissionDeniedError
    return access

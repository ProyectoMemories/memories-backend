"""Lo que comparten los casos de uso de las descripciones (A5)."""

import uuid
from dataclasses import replace

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.description import (
    Description,
    can_write_photo_text,
)
from app.modules.albums.entities.errors import (
    AlbumPermissionDeniedError,
    DescriptionNotFoundError,
)
from app.modules.albums.entities.photo import Photo
from app.modules.albums.use_cases.description_ports import (
    DescriptionGateway,
    DescriptionView,
)
from app.modules.albums.use_cases.photo_ports import PhotoView
from app.modules.albums.use_cases.ports import AlbumAccess


def shown_to(
    view: DescriptionView,
    user_id: uuid.UUID,
    role: AlbumRole,
    photo: Photo | None = None,
) -> DescriptionView:
    """Con lo que esa cuenta puede hacer, para que la app sepa qué botones
    mostrar; quien decide sigue siendo la API. En una foto, `can_change` dice
    si puede ponerle otro texto (RN-91); en uno suelto, si es su autor
    (RN-90)."""
    description = view.description
    can_change = (
        can_write_photo_text(photo, description, user_id, role)
        if photo is not None
        else description.can_be_changed_by(user_id, role)
    )
    return replace(
        view,
        can_change=can_change,
        can_delete=description.can_be_deleted_by(user_id, role),
    )


def photo_shown_to(view: PhotoView, user_id: uuid.UUID, role: AlbumRole) -> PhotoView:
    if view.description is None:
        return view
    shown = shown_to(view.description, user_id, role, view.photo)
    return replace(view, description=shown)


def writer_access(access: AlbumAccess) -> AlbumAccess:
    """Un lector recibe 403 sin buscar el texto (como las fotos, D93)."""
    if access.role is AlbumRole.VIEWER:
        raise AlbumPermissionDeniedError
    return access


def find_description(
    descriptions: DescriptionGateway, album_id: uuid.UUID, description_id: uuid.UUID
) -> Description:
    description = descriptions.find(album_id, description_id)
    if description is None:
        raise DescriptionNotFoundError
    return description


def find_view(
    descriptions: DescriptionGateway, album_id: uuid.UUID, description_id: uuid.UUID
) -> DescriptionView:
    view = descriptions.view(album_id, description_id)
    if view is None:  # alguien lo borró justo ahora
        raise DescriptionNotFoundError
    return view

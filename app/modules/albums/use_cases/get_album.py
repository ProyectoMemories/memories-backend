"""Caso de uso: ver un álbum con sus etiquetas (HU-03, HU-07) y cuántos textos
sueltos tiene (HU-36, P4 de A5).

Ajeno o inexistente: 404 (D60).
"""

import uuid

from app.modules.albums.entities.errors import AlbumNotFoundError
from app.modules.albums.use_cases.album_tags import visible_tags
from app.modules.albums.use_cases.description_ports import DescriptionGateway
from app.modules.albums.use_cases.ports import (
    AlbumAccess,
    AlbumDetail,
    AlbumGateway,
    TagGateway,
)


def album_detail(
    access: AlbumAccess,
    user_id: uuid.UUID,
    tags: TagGateway,
    descriptions: DescriptionGateway,
) -> AlbumDetail:
    """El álbum abierto, como lo devuelven ver, editar y cambiar la portada."""
    return AlbumDetail(
        access.album,
        access.role,
        visible_tags(tags, access, user_id),
        descriptions.count_standalone(access.album.id),
    )


class GetAlbum:
    def __init__(
        self,
        albums: AlbumGateway,
        tags: TagGateway,
        descriptions: DescriptionGateway,
    ) -> None:
        self._albums = albums
        self._tags = tags
        self._descriptions = descriptions

    def execute(self, user_id: uuid.UUID, album_id: uuid.UUID) -> AlbumDetail:
        access = self._albums.find_for_user(album_id, user_id)
        if access is None:
            raise AlbumNotFoundError
        return album_detail(access, user_id, self._tags, self._descriptions)

"""Caso de uso: ver un álbum (HU-03, RF-06). Ajeno o inexistente: 404 (D60)."""

import uuid

from app.modules.albums.entities.errors import AlbumNotFoundError
from app.modules.albums.use_cases.ports import AlbumAccess, AlbumGateway


class GetAlbum:
    def __init__(self, albums: AlbumGateway) -> None:
        self._albums = albums

    def execute(self, user_id: uuid.UUID, album_id: uuid.UUID) -> AlbumAccess:
        access = self._albums.find_for_user(album_id, user_id)
        if access is None:
            raise AlbumNotFoundError
        return access

"""Caso de uso: ver un álbum con sus etiquetas (HU-03, HU-07).

Ajeno o inexistente: 404 (D60).
"""

import uuid

from app.modules.albums.entities.errors import AlbumNotFoundError
from app.modules.albums.use_cases.album_tags import visible_tags
from app.modules.albums.use_cases.ports import AlbumDetail, AlbumGateway, TagGateway


class GetAlbum:
    def __init__(self, albums: AlbumGateway, tags: TagGateway) -> None:
        self._albums = albums
        self._tags = tags

    def execute(self, user_id: uuid.UUID, album_id: uuid.UUID) -> AlbumDetail:
        access = self._albums.find_for_user(album_id, user_id)
        if access is None:
            raise AlbumNotFoundError
        tags = visible_tags(self._tags, access, user_id)
        return AlbumDetail(access.album, access.role, tags)

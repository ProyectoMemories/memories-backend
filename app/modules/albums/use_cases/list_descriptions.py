"""Caso de uso: ver los textos sueltos del álbum (HU-36, RF-10, RN-60).

Los ven todos los miembros, también los lectores. En el orden del álbum
(RN-94), de a 30 con cursor (P3 de A5, Pt3 de A5b).
"""

import uuid

from app.modules.albums.entities.description import DESCRIPTIONS_PAGE_SIZE
from app.modules.albums.entities.errors import TextOrderChangedError
from app.modules.albums.use_cases.description_access import shown_to
from app.modules.albums.use_cases.description_ports import (
    DescriptionCursor,
    DescriptionGateway,
    DescriptionPage,
)
from app.modules.albums.use_cases.owner_access import member_access
from app.modules.albums.use_cases.ports import AlbumGateway


class ListDescriptions:
    def __init__(self, albums: AlbumGateway, descriptions: DescriptionGateway) -> None:
        self._albums = albums
        self._descriptions = descriptions

    def execute(
        self, user_id: uuid.UUID, album_id: uuid.UUID, after: DescriptionCursor | None
    ) -> DescriptionPage:
        access = member_access(self._albums, album_id, user_id)
        version = access.album.text_order_version
        if after is not None and after.order_version != version:
            raise TextOrderChangedError  # seguir mezclaría dos órdenes (HU-46)
        items = self._descriptions.list_standalone(
            access.album.id, DESCRIPTIONS_PAGE_SIZE + 1, after
        )
        has_more = len(items) > DESCRIPTIONS_PAGE_SIZE
        items = [
            shown_to(view, user_id, access.role)
            for view in items[:DESCRIPTIONS_PAGE_SIZE]
        ]
        next_cursor = DescriptionCursor.after(items[-1], version) if has_more else None
        return DescriptionPage(items, next_cursor)

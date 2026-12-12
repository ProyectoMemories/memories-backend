"""Caso de uso: mis álbumes, del más nuevo al más antiguo (HU-02, RF-06)."""

import uuid
from dataclasses import dataclass

from app.modules.albums.use_cases.ports import AlbumGateway, AlbumListItem

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


@dataclass(frozen=True)
class AlbumPage:
    items: list[AlbumListItem]
    next_cursor: uuid.UUID | None


class ListMyAlbums:
    def __init__(self, albums: AlbumGateway) -> None:
        self._albums = albums

    def execute(
        self,
        user_id: uuid.UUID,
        limit: int = DEFAULT_PAGE_SIZE,
        cursor: uuid.UUID | None = None,
    ) -> AlbumPage:
        limit = min(max(limit, 1), MAX_PAGE_SIZE)
        # Una fila de más dice si hay otra página sin contar todas.
        rows = self._albums.list_for_user(user_id, limit + 1, cursor)
        items = rows[:limit]
        has_more = len(rows) > limit
        return AlbumPage(items, items[-1].album.id if has_more else None)

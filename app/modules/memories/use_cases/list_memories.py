"""Caso de uso: los recuerdos del álbum (HU-04, RF-08).

Los ven todos los miembros, también los lectores (RN-60). Del más reciente al
más antiguo, de a 30 con cursor (P6).
"""

import uuid
from dataclasses import dataclass
from datetime import timedelta

from app.modules.memories.entities.memory import MEMORIES_PAGE_SIZE
from app.modules.memories.use_cases.memory_shown import ShownMemory, Viewer, shown_to
from app.modules.memories.use_cases.ports import (
    AlbumContent,
    MemoryCursor,
    MemoryGateway,
)
from app.shared.entities.clock import Clock


@dataclass(frozen=True)
class ShownMemoryPage:
    items: list[ShownMemory]
    next_cursor: MemoryCursor | None


class ListMemories:
    def __init__(
        self,
        content: AlbumContent,
        memories: MemoryGateway,
        clock: Clock,
        timeout: timedelta,
    ) -> None:
        self._content = content
        self._memories = memories
        self._clock = clock
        self._timeout = timeout

    def execute(
        self, user_id: uuid.UUID, album_id: uuid.UUID, after: MemoryCursor | None
    ) -> ShownMemoryPage:
        viewer = Viewer(user_id, self._content.role(album_id, user_id))
        views = self._memories.list_of(album_id, MEMORIES_PAGE_SIZE + 1, after)
        has_more = len(views) > MEMORIES_PAGE_SIZE
        views = views[:MEMORIES_PAGE_SIZE]
        now = self._clock()
        return ShownMemoryPage(
            items=[shown_to(view, viewer, now, self._timeout) for view in views],
            next_cursor=MemoryCursor.after(views[-1]) if has_more else None,
        )

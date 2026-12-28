"""Caso de uso: abrir un recuerdo (HU-05). Lo ve cualquier miembro (RN-60)."""

import uuid
from datetime import timedelta

from app.modules.memories.use_cases.memory_access import memory_access
from app.modules.memories.use_cases.memory_shown import ShownMemory, shown_to
from app.modules.memories.use_cases.ports import AlbumContent, MemoryGateway
from app.shared.entities.clock import Clock


class GetMemory:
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
        self, user_id: uuid.UUID, album_id: uuid.UUID, memory_id: uuid.UUID
    ) -> ShownMemory:
        access = memory_access(
            self._content, self._memories, user_id, album_id, memory_id
        )
        return shown_to(access.view, access.viewer, self._clock(), self._timeout)

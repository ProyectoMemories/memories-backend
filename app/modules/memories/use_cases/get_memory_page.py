"""Caso de uso: bajar una página de un recuerdo listo, o su miniatura
(HU-05). Cualquier miembro (RN-60); lo demás, 404 (D60)."""

import uuid

from app.modules.memories.entities.errors import MemoryNotFoundError
from app.modules.memories.entities.memory import thumbnail_key
from app.modules.memories.use_cases.page_ports import (
    PageStorage,
    StoredPage,
)
from app.modules.memories.use_cases.ports import (
    AlbumContent,
    MemoryGateway,
)


class GetMemoryPage:
    def __init__(
        self, content: AlbumContent, memories: MemoryGateway, storage: PageStorage
    ) -> None:
        self._content = content
        self._memories = memories
        self._storage = storage

    def execute(  # noqa: PLR0913 (quién, qué página y en qué tamaño)
        self,
        user_id: uuid.UUID,
        album_id: uuid.UUID,
        memory_id: uuid.UUID,
        position: int,
        *,
        thumbnail: bool,
    ) -> StoredPage:
        self._content.role(album_id, user_id)  # sin acceso, 404
        key = self._memories.page_key(album_id, memory_id, position)
        if key is None:
            raise MemoryNotFoundError
        return self._storage.get(thumbnail_key(key) if thumbnail else key)

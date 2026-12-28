"""Caso de uso: borrar un recuerdo con sus páginas (HU-06, RN-33, RN-58).

El dueño borra cualquiera; un editor, los suyos. Las claves se leen antes y
se borran de S3 después de confirmar: si S3 falla, la limpieza las recoge
(D97).
"""

import logging
import uuid

from app.modules.memories.entities.errors import MemoryPermissionDeniedError
from app.modules.memories.entities.memory import thumbnail_key
from app.modules.memories.use_cases.memory_access import memory_access
from app.modules.memories.use_cases.page_ports import (
    PageStorage,
    PageStorageError,
)
from app.modules.memories.use_cases.ports import (
    AlbumContent,
    MemoryGateway,
)
from app.shared.use_cases.ports import UnitOfWork

logger = logging.getLogger(__name__)


class DeleteMemory:
    def __init__(
        self,
        content: AlbumContent,
        memories: MemoryGateway,
        storage: PageStorage,
        unit_of_work: UnitOfWork,
    ) -> None:
        self._content = content
        self._memories = memories
        self._storage = storage
        self._unit_of_work = unit_of_work

    def execute(
        self, user_id: uuid.UUID, album_id: uuid.UUID, memory_id: uuid.UUID
    ) -> None:
        access = memory_access(
            self._content, self._memories, user_id, album_id, memory_id
        )
        if not access.view.memory.can_be_deleted_by(user_id, access.viewer.role):
            raise MemoryPermissionDeniedError
        pages = self._memories.page_keys_of(memory_id)
        self._memories.delete(album_id, memory_id)
        self._unit_of_work.commit()
        keys = [*pages, *map(thumbnail_key, pages)]
        try:
            self._storage.delete(keys)
        except PageStorageError:
            logger.warning(
                "No se borraron %d páginas; las borra la limpieza", len(keys)
            )

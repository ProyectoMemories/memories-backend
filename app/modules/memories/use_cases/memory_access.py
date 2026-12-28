"""Lo que comparten ver, bajar y borrar: el rol en el álbum y el recuerdo
de ese álbum, o 404 (D60)."""

import uuid
from dataclasses import dataclass

from app.modules.memories.entities.errors import MemoryNotFoundError
from app.modules.memories.use_cases.memory_shown import Viewer
from app.modules.memories.use_cases.ports import AlbumContent, MemoryGateway, MemoryView


@dataclass(frozen=True)
class MemoryAccess:
    viewer: Viewer
    view: MemoryView


def memory_access(
    content: AlbumContent,
    memories: MemoryGateway,
    user_id: uuid.UUID,
    album_id: uuid.UUID,
    memory_id: uuid.UUID,
) -> MemoryAccess:
    viewer = Viewer(user_id, content.role(album_id, user_id))
    view = memories.view(album_id, memory_id)
    if view is None:
        raise MemoryNotFoundError
    return MemoryAccess(viewer, view)

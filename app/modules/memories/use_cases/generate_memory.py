"""Caso de uso: generar un recuerdo (HU-01, HU-02, RF-08, RF-12).

En la petición solo se valida y se guarda "generándose"; las páginas las arma
RenderMemory después de responder (P1, D74).
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import timedelta

from app.modules.memories.entities.errors import (
    InvalidMemoryError,
    MemoryNotFoundError,
    MemoryPermissionDeniedError,
    TooManyMemoriesError,
)
from app.modules.memories.entities.memory import (
    ItemChoice,
    ItemKind,
    Memory,
    MemoryItem,
    can_generate,
    check_choices,
    memory_title,
)
from app.modules.memories.use_cases.memory_shown import ShownMemory, Viewer, shown_to
from app.modules.memories.use_cases.ports import (
    AlbumContent,
    AlbumContentFound,
    MemoryGateway,
)
from app.shared.entities.clock import Clock
from app.shared.use_cases.ports import UnitOfWork

# El mismo mensaje exista o no el id: no dice nada de otros álbumes.
_NOT_IN_ALBUM = "Algo de lo que elegiste ya no está en el álbum."


@dataclass(frozen=True)
class MemoryLimits:
    max_memories_per_user: int  # RN-59
    max_photos_per_memory: int  # RN-31
    generation_timeout: timedelta  # P1


class GenerateMemory:
    def __init__(
        self,
        content: AlbumContent,
        memories: MemoryGateway,
        unit_of_work: UnitOfWork,
        clock: Clock,
        limits: MemoryLimits,
    ) -> None:
        self._content = content
        self._memories = memories
        self._unit_of_work = unit_of_work
        self._clock = clock
        self._limits = limits

    def execute(
        self,
        user_id: uuid.UUID,
        album_id: uuid.UUID,
        title: str,
        choices: Sequence[ItemChoice],
    ) -> ShownMemory:
        viewer = Viewer(user_id, self._content.role(album_id, user_id))
        if not can_generate(viewer.role):
            raise MemoryPermissionDeniedError
        memory_title(title)
        check_choices(choices, self._limits.max_photos_per_memory)
        items = self._items(album_id, choices)
        if (
            self._memories.count_by_creator(user_id)
            >= self._limits.max_memories_per_user
        ):
            raise TooManyMemoriesError
        now = self._clock()
        memory = Memory.generate(
            album_id=album_id, creator_id=user_id, title=title, items=items, now=now
        )
        self._memories.add(memory, items)
        self._unit_of_work.commit()
        view = self._memories.view(album_id, memory.id)
        if view is None:  # recién confirmado: solo si lo borraron al instante
            raise MemoryNotFoundError
        return shown_to(view, viewer, now, self._limits.generation_timeout)

    def _items(
        self, album_id: uuid.UUID, choices: Sequence[ItemChoice]
    ) -> list[MemoryItem]:
        """Una sola consulta para todo lo elegido, filtrada por el álbum."""
        found = self._content.find(
            album_id,
            [c.photo_id for c in choices if c.photo_id is not None],
            [c.description_id for c in choices if c.description_id is not None],
        )
        return [
            _item(position, choice, found)
            for position, choice in enumerate(choices, start=1)
        ]


def _item(position: int, choice: ItemChoice, found: AlbumContentFound) -> MemoryItem:
    if choice.description_id is not None:
        if choice.description_id not in found.texts:
            raise InvalidMemoryError(_NOT_IN_ALBUM)
        return MemoryItem(position, ItemKind.DESCRIPTION, None, choice.description_id)
    photo = found.photos.get(choice.photo_id) if choice.photo_id else None
    if photo is None:
        raise InvalidMemoryError(_NOT_IN_ALBUM)
    if not choice.with_description:
        return MemoryItem(position, ItemKind.PHOTO, photo.id, None)
    if photo.description_id is None:
        raise InvalidMemoryError("Esa foto no tiene texto.")
    return MemoryItem(
        position, ItemKind.PHOTO_WITH_DESCRIPTION, photo.id, photo.description_id
    )

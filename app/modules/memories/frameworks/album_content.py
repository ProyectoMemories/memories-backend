"""AlbumContent sobre MemorySources de albums: lo único de albums que
memories usa (design §4, contrato de import-linter).

Traduce los datos de albums a los de memories y sus errores a los de
memories, por su categoría compartida, sin importar las clases de albums.
"""

import uuid
from collections.abc import Collection

from app.modules.albums.use_cases.memory_sources import MemorySources
from app.modules.memories.entities.errors import MemoryNotFoundError
from app.modules.memories.entities.memory import MemberRole
from app.modules.memories.use_cases.page_ports import (
    PageStorageError,
)
from app.modules.memories.use_cases.ports import (
    AlbumContentFound,
    ContentPhoto,
    ContentText,
)
from app.shared.entities.errors import NotFoundError, ServiceUnavailableError


class AlbumContentFromSources:
    """Cumple AlbumContent."""

    def __init__(self, sources: MemorySources) -> None:
        self._sources = sources

    def role(self, album_id: uuid.UUID, user_id: uuid.UUID) -> MemberRole:
        try:
            return MemberRole(self._sources.role(album_id, user_id))
        except NotFoundError as error:  # sin acceso o no existe: 404 (D60)
            raise MemoryNotFoundError from error

    def find(
        self,
        album_id: uuid.UUID,
        photo_ids: Collection[uuid.UUID],
        description_ids: Collection[uuid.UUID],
    ) -> AlbumContentFound:
        found = self._sources.sources(album_id, photo_ids, description_ids)
        return AlbumContentFound(
            photos={
                photo.id: ContentPhoto(
                    photo.id,
                    photo.file_key,
                    photo.description_id,
                    photo.description_text,
                )
                for photo in found.photos.values()
            },
            texts={
                text.id: ContentText(text.id, text.text)
                for text in found.texts.values()
            },
        )

    def photo_file(self, file_key: str) -> bytes:
        try:
            return self._sources.photo_file(file_key)
        except ServiceUnavailableError as error:  # el StorageError de las fotos
            raise PageStorageError("no se bajó una foto") from error

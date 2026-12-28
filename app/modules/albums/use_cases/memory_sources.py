"""Caso de uso: lo que memories necesita de un álbum (spec memories, design §4).

Es lo único de albums que memories usa (contrato de import-linter). Devuelve
datos simples, sin entidades de albums: el rol como texto, las fotos con su
clave en S3 y su texto, y los textos sueltos. Todo filtrado por el álbum,
después de revisar que la persona es miembro (D60, RNF-02).
"""

import uuid
from collections.abc import Collection
from dataclasses import dataclass
from typing import Protocol

from app.modules.albums.use_cases.owner_access import member_access
from app.modules.albums.use_cases.photo_ports import PhotoStorage
from app.modules.albums.use_cases.ports import AlbumGateway


@dataclass(frozen=True)
class SourcePhoto:
    id: uuid.UUID
    file_key: str
    description_id: uuid.UUID | None  # su texto, si tiene (RN-91)
    description_text: str | None


@dataclass(frozen=True)
class SourceText:
    """Un texto suelto del álbum (D34)."""

    id: uuid.UUID
    text: str


@dataclass(frozen=True)
class AlbumSources:
    photos: dict[uuid.UUID, SourcePhoto]
    texts: dict[uuid.UUID, SourceText]


class MemorySourceGateway(Protocol):
    """Dos consultas, sin una por foto: lo pedido que sea de este álbum."""

    def photos_with_text(
        self, album_id: uuid.UUID, photo_ids: Collection[uuid.UUID]
    ) -> list[SourcePhoto]: ...

    def standalone_texts(
        self, album_id: uuid.UUID, description_ids: Collection[uuid.UUID]
    ) -> list[SourceText]: ...


class MemorySources:
    def __init__(
        self,
        albums: AlbumGateway,
        sources: MemorySourceGateway,
        storage: PhotoStorage,
    ) -> None:
        self._albums = albums
        self._sources = sources
        self._storage = storage

    def role(self, album_id: uuid.UUID, user_id: uuid.UUID) -> str:
        """El rol: "owner", "editor" o "viewer". Sin acceso, AlbumNotFoundError."""
        return member_access(self._albums, album_id, user_id).role.value

    def sources(
        self,
        album_id: uuid.UUID,
        photo_ids: Collection[uuid.UUID],
        description_ids: Collection[uuid.UUID],
    ) -> AlbumSources:
        """Lo pedido que está en el álbum. Lo que falta no viene: quien llama
        decide qué hacer (un id ajeno se ve igual que uno que no existe)."""
        photos = (
            self._sources.photos_with_text(album_id, photo_ids) if photo_ids else []
        )
        texts = (
            self._sources.standalone_texts(album_id, description_ids)
            if description_ids
            else []
        )
        return AlbumSources(
            photos={photo.id: photo for photo in photos},
            texts={text.id: text for text in texts},
        )

    def photo_file(self, file_key: str) -> bytes:
        """El original guardado (sin EXIF, RN-86). StorageError si S3 falla."""
        return self._storage.get(file_key).data

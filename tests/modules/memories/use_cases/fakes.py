"""Dobles en memoria de los puertos de memories (CLAUDE.md §11)."""

import dataclasses
import uuid
from collections.abc import Collection, Iterable, Iterator, Sequence
from datetime import UTC, datetime

from app.modules.memories.entities.errors import MemoryNotFoundError
from app.modules.memories.entities.memory import (
    THUMBNAIL_SUFFIX,
    MemberRole,
    Memory,
    MemoryItem,
    MemoryStatus,
)
from app.modules.memories.use_cases.page_ports import (
    PageContent,
    PagePhoto,
    PageStorageError,
    RenderedPage,
    StoredPage,
)
from app.modules.memories.use_cases.ports import (
    AlbumContentFound,
    ContentPhoto,
    ContentText,
    MemoryCreator,
    MemoryCursor,
    MemoryView,
)

NOW = datetime(2026, 12, 28, 15, 0, tzinfo=UTC)
CREATOR = MemoryCreator("Ana", "Pérez", "ana")


class FakeUnitOfWork:
    def __init__(self) -> None:
        self.commits = 0

    def commit(self) -> None:
        self.commits += 1


class FakeMemoryGateway:
    """Cumple MemoryGateway."""

    def __init__(self) -> None:
        self.memories: dict[uuid.UUID, Memory] = {}
        self.items: dict[uuid.UUID, list[MemoryItem]] = {}
        self.pages: dict[uuid.UUID, list[str]] = {}
        self.locked: list[uuid.UUID] = []

    def add(self, memory: Memory, items: Sequence[MemoryItem]) -> None:
        self.memories[memory.id] = memory
        self.items[memory.id] = list(items)

    def find(self, album_id: uuid.UUID, memory_id: uuid.UUID) -> Memory | None:
        memory = self.memories.get(memory_id)
        return memory if memory and memory.album_id == album_id else None

    def view(self, album_id: uuid.UUID, memory_id: uuid.UUID) -> MemoryView | None:
        memory = self.find(album_id, memory_id)
        return self._view(memory) if memory else None

    def list_of(
        self, album_id: uuid.UUID, limit: int, cursor: MemoryCursor | None
    ) -> list[MemoryView]:
        found = sorted(
            (m for m in self.memories.values() if m.album_id == album_id),
            key=lambda m: (m.generated_at, m.id),
            reverse=True,
        )
        if cursor is not None:
            found = [
                m
                for m in found
                if (m.generated_at, m.id) < (cursor.generated_at, cursor.id)
            ]
        return [self._view(m) for m in found[:limit]]

    def count_by_creator(self, creator_id: uuid.UUID) -> int:
        self.locked.append(creator_id)
        return sum(m.creator_id == creator_id for m in self.memories.values())

    def count_in_album(self, album_id: uuid.UUID, started_after: datetime) -> int:
        return sum(
            m.album_id == album_id
            and (
                m.status is MemoryStatus.READY
                or (
                    m.status is MemoryStatus.GENERATING
                    and m.generated_at >= started_after
                )
            )
            for m in self.memories.values()
        )

    def items_of(self, memory_id: uuid.UUID) -> list[MemoryItem]:
        return list(self.items.get(memory_id, []))

    def mark_ready(
        self,
        memory_id: uuid.UUID,
        page_keys: Sequence[str],
        now: datetime,
        started_after: datetime,
    ) -> bool:
        memory = self.memories.get(memory_id)
        if memory is None or memory.status is not MemoryStatus.GENERATING:
            return False
        if memory.generated_at < started_after:
            return False
        self.memories[memory_id] = dataclasses.replace(
            memory, status=MemoryStatus.READY, page_count=len(page_keys)
        )
        self.pages[memory_id] = list(page_keys)
        return True

    def mark_failed(self, memory_id: uuid.UUID) -> None:
        memory = self.memories.get(memory_id)
        if memory is not None and memory.status is MemoryStatus.GENERATING:
            self.memories[memory_id] = dataclasses.replace(
                memory, status=MemoryStatus.FAILED
            )

    def page_key(
        self, album_id: uuid.UUID, memory_id: uuid.UUID, position: int
    ) -> str | None:
        memory = self.find(album_id, memory_id)
        keys = self.pages.get(memory_id, [])
        if memory is None or memory.status is not MemoryStatus.READY:
            return None
        return keys[position - 1] if 1 <= position <= len(keys) else None

    def page_keys_of(self, memory_id: uuid.UUID) -> list[str]:
        return list(self.pages.get(memory_id, []))

    def delete(self, album_id: uuid.UUID, memory_id: uuid.UUID) -> None:
        if self.find(album_id, memory_id) is not None:
            del self.memories[memory_id]
            self.items.pop(memory_id, None)
            self.pages.pop(memory_id, None)

    def known_keys(self, keys: Sequence[str]) -> set[str]:
        saved = {key for keys_of in self.pages.values() for key in keys_of}
        return {key for key in keys if key.removesuffix(THUMBNAIL_SUFFIX) in saved}

    def _view(self, memory: Memory) -> MemoryView:
        return MemoryView(memory, CREATOR if memory.creator_id else None)


class FakePageStorage:
    """Cumple PageStorage; con `failing` simula un S3 caído."""

    def __init__(self) -> None:
        self.files: dict[str, tuple[bytes, datetime | None]] = {}
        self.failing = False

    def put(self, key: str, data: bytes) -> None:
        self._check()
        self.files[key] = (data, None)

    def get(self, key: str) -> StoredPage:
        self._check()
        if key not in self.files:
            raise PageStorageError(key)
        return StoredPage(self.files[key][0], "image/jpeg")

    def delete(self, keys: Iterable[str]) -> None:
        self._check()
        for key in list(keys):
            self.files.pop(key, None)

    def keys_older_than(self, prefix: str, before: datetime) -> Iterator[str]:
        self._check()
        for key, (_, saved_at) in list(self.files.items()):
            if key.startswith(prefix) and saved_at is not None and saved_at < before:
                yield key

    def _check(self) -> None:
        if self.failing:
            raise PageStorageError("caído")


class FakePageRenderer:
    """Cumple PageRenderer: una página por foto del collage no; una sola para
    el collage y una por elemento del libro, con lo que recibió dentro."""

    def __init__(self) -> None:
        self.collages: list[list[PagePhoto]] = []
        self.books: list[list[PageContent]] = []

    def collage(self, photos: Sequence[PagePhoto]) -> RenderedPage:
        self.collages.append(list(photos))
        return RenderedPage(b"collage", b"collage-mini")

    def book(self, contents: Sequence[PageContent]) -> list[RenderedPage]:
        self.books.append(list(contents))
        return [RenderedPage(f"p{n}".encode(), b"mini") for n, _ in enumerate(contents)]


class FakeAlbumContent:
    """Cumple AlbumContent. `roles` dice quién es miembro; lo demás, 404."""

    def __init__(self) -> None:
        self.roles: dict[tuple[uuid.UUID, uuid.UUID], MemberRole] = {}
        self.photos: dict[uuid.UUID, tuple[uuid.UUID, ContentPhoto]] = {}
        self.texts: dict[uuid.UUID, tuple[uuid.UUID, ContentText]] = {}
        self.files: dict[str, bytes] = {}

    def role(self, album_id: uuid.UUID, user_id: uuid.UUID) -> MemberRole:
        role = self.roles.get((album_id, user_id))
        if role is None:
            raise MemoryNotFoundError
        return role

    def find(
        self,
        album_id: uuid.UUID,
        photo_ids: Collection[uuid.UUID],
        description_ids: Collection[uuid.UUID],
    ) -> AlbumContentFound:
        return AlbumContentFound(
            photos={
                pid: photo
                for pid, (aid, photo) in self.photos.items()
                if aid == album_id and pid in photo_ids
            },
            texts={
                tid: text
                for tid, (aid, text) in self.texts.items()
                if aid == album_id and tid in description_ids
            },
        )

    def photo_file(self, file_key: str) -> bytes:
        if file_key not in self.files:
            raise PageStorageError(file_key)
        return self.files[file_key]

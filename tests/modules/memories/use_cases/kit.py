"""Un álbum de prueba con sus personas, fotos y textos, y los casos de uso
de memories armados sobre los dobles."""

import uuid
from datetime import datetime, timedelta

from app.modules.memories.entities.memory import ItemChoice, MemberRole
from app.modules.memories.use_cases.delete_memory import DeleteMemory
from app.modules.memories.use_cases.generate_memory import GenerateMemory, MemoryLimits
from app.modules.memories.use_cases.get_memory import GetMemory
from app.modules.memories.use_cases.get_memory_page import GetMemoryPage
from app.modules.memories.use_cases.list_memories import ListMemories
from app.modules.memories.use_cases.memory_shown import ShownMemory
from app.modules.memories.use_cases.ports import ContentPhoto, ContentText
from app.modules.memories.use_cases.render_memory import RenderMemory
from tests.modules.memories.use_cases.fakes import (
    NOW,
    FakeAlbumContent,
    FakeMemoryGateway,
    FakePageRenderer,
    FakePageStorage,
    FakeUnitOfWork,
)

TIMEOUT = timedelta(minutes=10)


class MemoriesKit:
    def __init__(self) -> None:
        self.content = FakeAlbumContent()
        self.memories = FakeMemoryGateway()
        self.storage = FakePageStorage()
        self.renderer = FakePageRenderer()
        self.unit_of_work = FakeUnitOfWork()
        self.now = NOW
        self.limits = MemoryLimits(
            max_memories_per_user=3,
            max_photos_per_memory=10,
            generation_timeout=TIMEOUT,
        )
        self.album_id = uuid.uuid4()
        self.owner, self.editor, self.viewer = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        for user, role in (
            (self.owner, MemberRole.OWNER),
            (self.editor, MemberRole.EDITOR),
            (self.viewer, MemberRole.VIEWER),
        ):
            self.content.roles[(self.album_id, user)] = role

    def clock(self) -> datetime:
        return self.now

    def photo(
        self, text: str | None = None, album_id: uuid.UUID | None = None
    ) -> ContentPhoto:
        photo_id = uuid.uuid4()
        photo = ContentPhoto(
            id=photo_id,
            file_key=f"albums/x/photos/{photo_id}",
            description_id=uuid.uuid4() if text else None,
            description_text=text,
        )
        self.content.photos[photo_id] = (album_id or self.album_id, photo)
        self.content.files[photo.file_key] = f"foto {photo_id}".encode()
        return photo

    def text(self, value: str = "Un día para no olvidar") -> ContentText:
        text = ContentText(uuid.uuid4(), value)
        self.content.texts[text.id] = (self.album_id, text)
        return text

    def generate(
        self,
        choices: list[ItemChoice],
        user: uuid.UUID | None = None,
        title: str = "Playa",
    ) -> ShownMemory:
        return GenerateMemory(
            self.content, self.memories, self.unit_of_work, self.clock, self.limits
        ).execute(user or self.owner, self.album_id, title, choices)

    def render(self, memory_id: uuid.UUID) -> None:
        RenderMemory(
            self.content,
            self.memories,
            self.storage,
            self.renderer,
            self.unit_of_work,
            self.clock,
            TIMEOUT,
        ).execute(self.album_id, memory_id)

    def ready(self, user: uuid.UUID | None = None, photos: int = 1) -> uuid.UUID:
        """Un recuerdo ya armado, de [user] (el dueño si no se dice)."""
        choices = [ItemChoice(photo_id=self.photo().id) for _ in range(photos)]
        memory_id = self.generate(choices, user=user).view.memory.id
        self.render(memory_id)
        return memory_id

    def list_memories(self) -> ListMemories:
        return ListMemories(self.content, self.memories, self.clock, TIMEOUT)

    def get_memory(self) -> GetMemory:
        return GetMemory(self.content, self.memories, self.clock, TIMEOUT)

    def get_page(self) -> GetMemoryPage:
        return GetMemoryPage(self.content, self.memories, self.storage)

    def delete_memory(self) -> DeleteMemory:
        return DeleteMemory(
            self.content, self.memories, self.storage, self.unit_of_work
        )

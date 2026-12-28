"""Recuerdos → respuestas. No expone creator_id ni claves de S3."""

from app.modules.memories.adapters.presenters.memory_cursor import (
    encode_memory_cursor,
)
from app.modules.memories.adapters.presenters.memory_responses import (
    MemoryCreatorResponse,
    MemoryPageResponse,
    MemoryResponse,
)
from app.modules.memories.entities.memory import MemoryStatus
from app.modules.memories.use_cases.list_memories import ShownMemoryPage
from app.modules.memories.use_cases.memory_shown import ShownMemory


def present_memory(shown: ShownMemory) -> MemoryResponse:
    memory, creator = shown.view.memory, shown.view.creator
    return MemoryResponse(
        id=memory.id,
        title=memory.title,
        output_type=memory.output_type,
        status=shown.status,
        generated_at=memory.generated_at,
        created_by=(
            MemoryCreatorResponse(
                first_name=creator.first_name,
                paternal_surname=creator.paternal_surname,
                username=creator.username,
            )
            if creator
            else None
        ),
        page_count=memory.page_count if shown.status is MemoryStatus.READY else 0,
        photo_count=memory.photo_count,
        text_count=memory.text_count,
        can_delete=shown.can_delete,
    )


def present_memory_page(page: ShownMemoryPage) -> MemoryPageResponse:
    return MemoryPageResponse(
        items=[present_memory(shown) for shown in page.items],
        next_cursor=encode_memory_cursor(page.next_cursor),
    )

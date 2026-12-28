"""Inyección de dependencias de los controllers de memories.

Igual que en albums: `main.open_request_scope` deja en `request.state.memories`
la fábrica de interactores de la petición (CLAUDE.md §7).

`CurrentUser` se toma de auth solo aquí (contrato de import-linter en
pyproject.toml).
"""

import uuid
from collections.abc import Callable
from typing import Annotated, Protocol

from fastapi import Depends, Request

from app.modules.auth.adapters.controllers.dependencies import CurrentUser
from app.modules.memories.use_cases.delete_memory import DeleteMemory
from app.modules.memories.use_cases.generate_memory import GenerateMemory
from app.modules.memories.use_cases.get_memory import GetMemory
from app.modules.memories.use_cases.get_memory_page import GetMemoryPage
from app.modules.memories.use_cases.list_memories import ListMemories

__all__ = ["CurrentUser", "UseCases"]


class MemoriesUseCases(Protocol):
    """Lo que los controllers necesitan; lo implementa frameworks/composition.py."""

    def generate_memory(self) -> GenerateMemory: ...

    def render_later(self) -> Callable[[uuid.UUID, uuid.UUID], None]:
        """El armado que corre después de responder (P1)."""
        ...

    def list_memories(self) -> ListMemories: ...

    def get_memory(self) -> GetMemory: ...

    def get_memory_page(self) -> GetMemoryPage: ...

    def delete_memory(self) -> DeleteMemory: ...


def get_memories_use_cases(request: Request) -> MemoriesUseCases:
    use_cases: MemoriesUseCases = request.state.memories  # lo deja open_request_scope
    return use_cases


UseCases = Annotated[MemoriesUseCases, Depends(get_memories_use_cases)]

"""Composición de memories: conecta cada puerto con su adaptador."""

import logging
import uuid
from collections.abc import Callable
from datetime import timedelta

from sqlalchemy.orm import Session, sessionmaker

from app.modules.albums.use_cases.memory_sources import MemorySources
from app.modules.memories.adapters.gateways.memory_gateway import SqlMemoryGateway
from app.modules.memories.adapters.services.pillow_page_renderer import (
    PillowPageRenderer,
)
from app.modules.memories.frameworks.album_content import AlbumContentFromSources
from app.modules.memories.use_cases.delete_memory import DeleteMemory
from app.modules.memories.use_cases.generate_memory import GenerateMemory, MemoryLimits
from app.modules.memories.use_cases.get_memory import GetMemory
from app.modules.memories.use_cases.get_memory_page import GetMemoryPage
from app.modules.memories.use_cases.list_memories import ListMemories
from app.modules.memories.use_cases.page_ports import (
    PageStorage,
)
from app.modules.memories.use_cases.render_memory import RenderMemory
from app.shared.adapters.sql_unit_of_work import SqlUnitOfWork
from app.shared.entities.clock import Clock, utc_now
from app.shared.frameworks.config import Settings

logger = logging.getLogger(__name__)

MemorySourcesFactory = Callable[[Session], MemorySources]


def memory_limits(settings: Settings) -> MemoryLimits:
    return MemoryLimits(
        max_memories_per_user=settings.max_memories_per_user,
        max_photos_per_memory=settings.max_photos_per_memory,
        generation_timeout=timedelta(
            minutes=settings.memory_generation_timeout_minutes
        ),
    )


class AlbumMemoryCounter:
    """Cuenta los recuerdos del álbum que no se ven fallidos (P6)."""

    def __init__(
        self, memories: SqlMemoryGateway, clock: Clock, timeout: timedelta
    ) -> None:
        self._memories = memories
        self._clock = clock
        self._timeout = timeout

    def count_in_album(self, album_id: uuid.UUID) -> int:
        started_after = self._clock() - self._timeout
        return self._memories.count_in_album(album_id, started_after)


class MemoriesUseCaseFactory:
    """Interactores de una petición; implementa MemoriesUseCases (controllers)."""

    def __init__(self, module: "MemoriesModule", session: Session) -> None:
        self._module = module
        self._content = AlbumContentFromSources(module.memory_sources(session))
        self._memories = SqlMemoryGateway(session)
        self._unit_of_work = SqlUnitOfWork(session)

    def generate_memory(self) -> GenerateMemory:
        module = self._module
        return GenerateMemory(
            self._content,
            self._memories,
            self._unit_of_work,
            module.clock,
            module.limits,
        )

    def render_later(self) -> Callable[[uuid.UUID, uuid.UUID], None]:
        return self._module.render

    def list_memories(self) -> ListMemories:
        timeout = self._module.limits.generation_timeout
        return ListMemories(self._content, self._memories, self._module.clock, timeout)

    def get_memory(self) -> GetMemory:
        timeout = self._module.limits.generation_timeout
        return GetMemory(self._content, self._memories, self._module.clock, timeout)

    def get_memory_page(self) -> GetMemoryPage:
        return GetMemoryPage(self._content, self._memories, self._module.storage)

    def delete_memory(self) -> DeleteMemory:
        return DeleteMemory(
            self._content, self._memories, self._module.storage, self._unit_of_work
        )


class MemoriesModule:
    def __init__(
        self,
        settings: Settings,
        sessions: sessionmaker[Session],
        storage: PageStorage,
        memory_sources: MemorySourcesFactory,
        clock: Clock = utc_now,
    ) -> None:
        self.limits = memory_limits(settings)
        self.storage = storage
        self.memory_sources = memory_sources
        self.clock = clock
        self._sessions = sessions
        self._renderer = PillowPageRenderer()

    def use_cases(self, session: Session) -> MemoriesUseCaseFactory:
        return MemoriesUseCaseFactory(self, session)

    def memory_counter(self, session: Session) -> "AlbumMemoryCounter":
        """Lo que albums usa para `memory_count` (cumple su MemoryCounter)."""
        timeout = self.limits.generation_timeout
        return AlbumMemoryCounter(SqlMemoryGateway(session), self.clock, timeout)

    def render(self, album_id: uuid.UUID, memory_id: uuid.UUID) -> None:
        """Arma el recuerdo después de responder, con su propia sesión (P1,
        D74). Un fallo de la base se registra: el plazo lo muestra fallido y
        la limpieza recoge lo subido."""
        try:
            with self._sessions() as session:
                RenderMemory(
                    AlbumContentFromSources(self.memory_sources(session)),
                    SqlMemoryGateway(session),
                    self.storage,
                    self._renderer,
                    SqlUnitOfWork(session),
                    self.clock,
                    self.limits.generation_timeout,
                ).execute(album_id, memory_id)
        except Exception:
            logger.exception("El armado del recuerdo %s falló", memory_id)

"""Cómo ve un recuerdo quien lo pide: su estado visible y si lo puede borrar
(P1, RN-33). Lo usan generar, listar y ver."""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.modules.memories.entities.memory import MemberRole, MemoryStatus
from app.modules.memories.use_cases.ports import MemoryView


@dataclass(frozen=True)
class ShownMemory:
    view: MemoryView
    status: MemoryStatus
    can_delete: bool


@dataclass(frozen=True)
class Viewer:
    user_id: uuid.UUID
    role: MemberRole


def shown_to(
    view: MemoryView, viewer: Viewer, now: datetime, timeout: timedelta
) -> ShownMemory:
    memory = view.memory
    return ShownMemory(
        view=view,
        status=memory.shown_status(now, timeout),
        can_delete=memory.can_be_deleted_by(viewer.user_id, viewer.role),
    )

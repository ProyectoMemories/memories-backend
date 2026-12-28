"""MemoryGateway con SQLAlchemy sobre memory, memory_item y memory_page (M1).

Toda lectura filtra por el álbum: el caso de uso ya revisó que la cuenta es
miembro de ese álbum (D60, RNF-02).
"""

import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import ColumnElement, and_, delete, func, or_, select, tuple_, update
from sqlalchemy.orm import Session

from app.modules.memories.adapters.gateways.memory_rows import (
    item_record,
    to_item,
    to_view,
    views,
)
from app.modules.memories.adapters.gateways.orm_models import (
    MemoryItemRecord,
    MemoryPageRecord,
    MemoryRecord,
)
from app.modules.memories.entities.memory import (
    THUMBNAIL_SUFFIX,
    Memory,
    MemoryItem,
    MemoryStatus,
)
from app.modules.memories.use_cases.ports import MemoryCursor, MemoryView
from app.shared.entities.ids import new_id

# Espacio de los bloqueos de memories: separa sus claves de las de otros
# bloqueos que se agreguen después.
_LOCK_SPACE = 108  # D108


class SqlMemoryGateway:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, memory: Memory, items: Sequence[MemoryItem]) -> None:
        self._session.add(
            MemoryRecord(
                id=memory.id,
                album_id=memory.album_id,
                creator_id=memory.creator_id,
                title=memory.title,
                output_type=memory.output_type,
                status=memory.status,
                generated_at=memory.generated_at,
            )
        )
        # El recuerdo primero: memory_item lo referencia (fk_memory_item_memory).
        self._session.flush()
        self._session.add_all(item_record(memory, item) for item in items)
        self._session.flush()

    def find(self, album_id: uuid.UUID, memory_id: uuid.UUID) -> Memory | None:
        found = self.view(album_id, memory_id)
        return found.memory if found else None

    def view(self, album_id: uuid.UUID, memory_id: uuid.UUID) -> MemoryView | None:
        query = views().where(
            MemoryRecord.id == memory_id, MemoryRecord.album_id == album_id
        )
        row = self._session.execute(query).one_or_none()
        return to_view(row) if row else None

    def list_of(
        self, album_id: uuid.UUID, limit: int, cursor: MemoryCursor | None
    ) -> list[MemoryView]:
        query = views().where(MemoryRecord.album_id == album_id)
        if cursor is not None:
            query = query.where(
                tuple_(MemoryRecord.generated_at, MemoryRecord.id)
                < tuple_(cursor.generated_at, cursor.id)
            )
        query = query.order_by(
            MemoryRecord.generated_at.desc(), MemoryRecord.id.desc()
        ).limit(limit)
        return [to_view(row) for row in self._session.execute(query)]

    def count_by_creator(self, creator_id: uuid.UUID) -> int:
        # Bloqueo de la transacción, no de la fila de app_user: memories no la
        # toca. Se suelta solo al confirmar o deshacer (RN-59).
        # La clave es un hash del id completo: los primeros bytes de un UUIDv7
        # son la hora y dos cuentas del mismo milisegundo se frenarían.
        lock = func.pg_advisory_xact_lock(_LOCK_SPACE, func.hashtext(str(creator_id)))
        self._session.execute(select(lock))
        query = select(func.count()).where(MemoryRecord.creator_id == creator_id)
        return self._session.scalar(query) or 0

    def count_in_album(self, album_id: uuid.UUID, started_after: datetime) -> int:
        query = select(func.count()).where(
            MemoryRecord.album_id == album_id,
            _alive(started_after),
        )
        return self._session.scalar(query) or 0

    def items_of(self, memory_id: uuid.UUID) -> list[MemoryItem]:
        query = (
            select(MemoryItemRecord)
            .where(MemoryItemRecord.memory_id == memory_id)
            .order_by(MemoryItemRecord.position)
        )
        return [to_item(record) for record in self._session.scalars(query)]

    def mark_ready(
        self,
        memory_id: uuid.UUID,
        page_keys: Sequence[str],
        now: datetime,
        started_after: datetime,
    ) -> bool:
        # El plazo va en el mismo UPDATE: uno que ya se mostró fallido nunca
        # pasa a listo.
        ready = self._session.execute(
            update(MemoryRecord)
            .where(
                MemoryRecord.id == memory_id,
                MemoryRecord.status == MemoryStatus.GENERATING,
                MemoryRecord.generated_at >= started_after,
            )
            .values(status=MemoryStatus.READY)
            .returning(MemoryRecord.id)
        ).one_or_none()
        if ready is None:
            return False  # lo borraron, o pasó el plazo
        self._session.add_all(
            MemoryPageRecord(
                id=new_id(),
                memory_id=memory_id,
                position=position,
                file_key=key,
                created_at=now,
            )
            for position, key in enumerate(page_keys, start=1)
        )
        self._session.flush()
        return True

    def mark_failed(self, memory_id: uuid.UUID) -> None:
        self._session.execute(
            update(MemoryRecord)
            .where(
                MemoryRecord.id == memory_id,
                MemoryRecord.status == MemoryStatus.GENERATING,
            )
            .values(status=MemoryStatus.FAILED)
        )
        self._session.flush()

    def page_key(
        self, album_id: uuid.UUID, memory_id: uuid.UUID, position: int
    ) -> str | None:
        query = (
            select(MemoryPageRecord.file_key)
            .join(MemoryRecord, MemoryRecord.id == MemoryPageRecord.memory_id)
            .where(
                MemoryRecord.album_id == album_id,
                MemoryRecord.id == memory_id,
                MemoryRecord.status == MemoryStatus.READY,
                MemoryPageRecord.position == position,
            )
        )
        return self._session.scalar(query)

    def page_keys_of(self, memory_id: uuid.UUID) -> list[str]:
        query = select(MemoryPageRecord.file_key).where(
            MemoryPageRecord.memory_id == memory_id
        )
        return list(self._session.scalars(query))

    def delete(self, album_id: uuid.UUID, memory_id: uuid.UUID) -> None:
        # Sus elementos y páginas se van en cascada (fk_memory_item_memory,
        # fk_memory_page_memory).
        self._session.execute(
            delete(MemoryRecord).where(
                MemoryRecord.id == memory_id, MemoryRecord.album_id == album_id
            )
        )
        self._session.flush()

    def known_keys(self, keys: Sequence[str]) -> set[str]:
        # La miniatura es de la página cuya clave lleva delante.
        bases = {key: key.removesuffix(THUMBNAIL_SUFFIX) for key in keys}
        if not bases:
            return set()
        query = select(MemoryPageRecord.file_key).where(
            MemoryPageRecord.file_key.in_(set(bases.values()))
        )
        pages = set(self._session.scalars(query))
        return {key for key, base in bases.items() if base in pages}


def _alive(started_after: datetime) -> ColumnElement[bool]:
    """Listo, o generándose dentro del plazo: los que no se ven fallidos (P1)."""
    return or_(
        MemoryRecord.status == MemoryStatus.READY,
        and_(
            MemoryRecord.status == MemoryStatus.GENERATING,
            MemoryRecord.generated_at >= started_after,
        ),
    )

"""La consulta de un recuerdo con su creador y sus conteos, y sus conversiones.

Los conteos (fotos, textos y páginas) van en la misma consulta, con
subconsultas por recuerdo: la lista no hace una consulta por fila.
"""

from sqlalchemy import Row, Select, func, select
from sqlalchemy.sql.elements import ColumnElement

from app.modules.memories.adapters.gateways.orm_models import (
    CreatorRecord,
    MemoryItemRecord,
    MemoryPageRecord,
    MemoryRecord,
)
from app.modules.memories.entities.memory import ItemKind, Memory, MemoryItem
from app.modules.memories.use_cases.ports import MemoryCreator, MemoryView
from app.shared.entities.ids import new_id

ViewRow = Row[MemoryRecord, str | None, str | None, str | None, int, int, int]


def _count_items(*kinds: ItemKind) -> ColumnElement[int]:
    return (
        select(func.count())
        .where(
            MemoryItemRecord.memory_id == MemoryRecord.id,
            MemoryItemRecord.item_kind.in_(kinds),
        )
        .scalar_subquery()
    )


def _count_pages() -> ColumnElement[int]:
    return (
        select(func.count())
        .where(MemoryPageRecord.memory_id == MemoryRecord.id)
        .scalar_subquery()
    )


def views() -> Select[MemoryRecord, str | None, str | None, str | None, int, int, int]:
    return select(
        MemoryRecord,
        CreatorRecord.first_name,
        CreatorRecord.paternal_surname,
        CreatorRecord.username,
        _count_items(ItemKind.PHOTO, ItemKind.PHOTO_WITH_DESCRIPTION),
        _count_items(ItemKind.DESCRIPTION, ItemKind.PHOTO_WITH_DESCRIPTION),
        _count_pages(),
    ).outerjoin(CreatorRecord, CreatorRecord.id == MemoryRecord.creator_id)


def to_view(row: ViewRow) -> MemoryView:
    record, first_name, paternal_surname, username, photos, texts, pages = row
    memory = Memory(
        id=record.id,
        album_id=record.album_id,
        creator_id=record.creator_id,
        title=record.title,
        output_type=record.output_type,
        status=record.status,
        generated_at=record.generated_at,
        photo_count=photos,
        text_count=texts,
        page_count=pages,
    )
    # Sin cuenta (RN-15) el creador queda en None.
    creator = (
        MemoryCreator(first_name, paternal_surname or "", username or "")
        if first_name is not None
        else None
    )
    return MemoryView(memory, creator)


def item_record(memory: Memory, item: MemoryItem) -> MemoryItemRecord:
    return MemoryItemRecord(
        id=new_id(),
        memory_id=memory.id,
        album_id=memory.album_id,
        position=item.position,
        item_kind=item.kind,
        photo_id=item.photo_id,
        description_id=item.description_id,
    )


def to_item(record: MemoryItemRecord) -> MemoryItem:
    return MemoryItem(
        position=record.position,
        kind=record.item_kind,
        photo_id=record.photo_id,
        description_id=record.description_id,
    )

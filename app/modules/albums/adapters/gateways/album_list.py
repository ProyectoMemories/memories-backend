"""Consulta de la lista de Inicio: mis álbumes con su dueño (HU-02, HU-13).

Aparte de album_gateway.py para no pasar de ~150 líneas.
"""

import uuid
from collections.abc import Callable

from sqlalchemy import Row, Select, String, Subquery, cast, literal, select, union_all

from app.modules.albums.adapters.gateways.orm_models import (
    AlbumMemberRecord,
    AlbumRecord,
    PersonRecord,
)
from app.modules.albums.entities.album import Album, AlbumRole
from app.modules.albums.use_cases.ports import AlbumListItem, AlbumOwner

ListRow = Row[AlbumRecord, str, str, str, str]


def albums_of(
    user_id: uuid.UUID, limit: int, before: uuid.UUID | None
) -> Select[AlbumRecord, str, str, str, str]:
    """Del más nuevo al más antiguo, por id (UUIDv7) y no con OFFSET: un
    álbum nuevo no corre las páginas."""
    mine = _mine(user_id, before)
    return (
        select(
            AlbumRecord,
            mine.c.role,
            PersonRecord.first_name,
            PersonRecord.paternal_surname,
            PersonRecord.username,
        )
        .join(mine, mine.c.album_id == AlbumRecord.id)
        .join(PersonRecord, PersonRecord.id == AlbumRecord.owner_id)
        .order_by(AlbumRecord.id.desc())
        .limit(limit)
    )


def to_list_item(
    row: ListRow, to_entity: Callable[[AlbumRecord], Album]
) -> AlbumListItem:
    record, role, first_name, paternal_surname, username = row
    return AlbumListItem(
        to_entity(record),
        AlbumRole(role),
        AlbumOwner(first_name, paternal_surname, username),
    )


def _mine(user_id: uuid.UUID, before: uuid.UUID | None) -> Subquery:
    """Ids de sus álbumes con su rol: los propios y los compartidos.

    Dos consultas con UNION ALL en vez de un OR sobre el outer join, para que
    cada una use su índice (uq_album_owner_name_ci e ix_album_member_user).
    """
    owned = select(
        AlbumRecord.id.label("album_id"), literal(AlbumRole.OWNER.value).label("role")
    ).where(AlbumRecord.owner_id == user_id)
    shared = select(
        AlbumMemberRecord.album_id, cast(AlbumMemberRecord.role, String)
    ).where(AlbumMemberRecord.user_id == user_id)
    if before is not None:
        owned = owned.where(AlbumRecord.id < before)
        shared = shared.where(AlbumMemberRecord.album_id < before)
    return union_all(owned, shared).subquery("mine")

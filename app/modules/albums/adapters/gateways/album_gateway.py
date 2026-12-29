"""AlbumGateway con SQLAlchemy sobre album y album_member.

Toda lectura filtra por la cuenta: dueño o miembro (04-arquitectura §2,
RNF-02). Así ningún caso de uso puede traer un álbum ajeno por error.
"""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Row, Select, delete, exists, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.albums.adapters.gateways.album_list import albums_of, to_list_item
from app.modules.albums.adapters.gateways.orm_models import (
    AlbumMemberRecord,
    AlbumRecord,
    MemberRole,
)
from app.modules.albums.entities.album import (
    Album,
    AlbumCover,
    AlbumDates,
    AlbumRole,
    Category,
)
from app.modules.albums.entities.errors import AlbumNameTakenError
from app.modules.albums.use_cases.ports import AlbumAccess, AlbumListItem

_UNIQUE_VIOLATION = "23505"
_NAME_INDEX = "uq_album_owner_name_ci"


class SqlAlbumGateway:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, album: Album) -> None:
        record = AlbumRecord(id=album.id, owner_id=album.owner_id)
        _copy(album, record)
        record.created_at = album.created_at
        record.updated_at = album.updated_at
        with self._name_conflicts():
            self._session.add(record)
            self._session.flush()

    def find_for_user(
        self, album_id: uuid.UUID, user_id: uuid.UUID, *, for_update: bool = False
    ) -> AlbumAccess | None:
        query = _visible_to(user_id).where(AlbumRecord.id == album_id)
        if for_update:
            # Se bloquea en una sentencia y se lee en otra: si hubo que esperar,
            # la segunda ya ve el rol que dejó la otra transacción. En una sola,
            # PostgreSQL devuelve el album_member de antes de esperar.
            self._session.execute(
                select(AlbumRecord.id)
                .where(AlbumRecord.id == album_id)
                .with_for_update()
            )
            query = query.execution_options(populate_existing=True)
        row = self._session.execute(query).one_or_none()
        return _to_access(row, user_id) if row else None

    def owner_has_name(
        self, owner_id: uuid.UUID, name: str, *, except_id: uuid.UUID | None = None
    ) -> bool:
        condition = (AlbumRecord.owner_id == owner_id) & (
            func.lower(AlbumRecord.name) == func.lower(name)
        )
        if except_id is not None:
            condition &= AlbumRecord.id != except_id
        return bool(self._session.scalar(select(exists().where(condition))))

    def list_for_user(
        self, user_id: uuid.UUID, limit: int, before: uuid.UUID | None
    ) -> list[AlbumListItem]:
        query = albums_of(user_id, limit, before)
        return [to_list_item(row, _to_entity) for row in self._session.execute(query)]

    def save(self, album: Album) -> Album:
        # También por dueño: ninguna escritura depende solo de que el caso de
        # uso haya revisado el acceso antes.
        record = self._session.scalars(
            select(AlbumRecord).where(
                AlbumRecord.id == album.id, AlbumRecord.owner_id == album.owner_id
            )
        ).one_or_none()
        if record is None:
            raise LookupError(f"No existe el álbum {album.id} de ese dueño")
        _copy(album, record)
        with self._name_conflicts():
            self._session.flush()
        # updated_at lo pone el trigger: se vuelve a leer.
        self._session.refresh(record, ["updated_at"])
        return _to_entity(record)

    def delete(self, album_id: uuid.UUID, owner_id: uuid.UUID) -> None:
        # Las claves foráneas de la 0001 borran el contenido en cascada (RN-26).
        self._session.execute(
            delete(AlbumRecord)
            .where(AlbumRecord.id == album_id, AlbumRecord.owner_id == owner_id)
            .execution_options(synchronize_session=False)
        )

    def set_cover(self, album_id: uuid.UUID, cover: AlbumCover | None) -> None:
        self._session.execute(
            update(AlbumRecord)
            .where(AlbumRecord.id == album_id)
            .values(
                cover_photo_id=cover.photo_id if cover else None,
                cover_upload_key=cover.upload_key if cover else None,
            )
        )

    @contextmanager
    def _name_conflicts(self) -> Iterator[None]:
        try:
            yield
        except IntegrityError as error:
            # Tras un flush fallido SQLAlchemy exige el rollback.
            self._session.rollback()
            orig = error.orig
            if (
                getattr(orig, "sqlstate", None) == _UNIQUE_VIOLATION
                and getattr(getattr(orig, "diag", None), "constraint_name", None)
                == _NAME_INDEX
            ):
                raise AlbumNameTakenError from error
            raise


def _visible_to(
    user_id: uuid.UUID,
) -> Select[AlbumRecord, MemberRole]:
    """Álbumes donde la cuenta es dueña o miembro, con su rol de miembro."""
    return (
        select(AlbumRecord, AlbumMemberRecord.role)
        .outerjoin(
            AlbumMemberRecord,
            (AlbumMemberRecord.album_id == AlbumRecord.id)
            & (AlbumMemberRecord.user_id == user_id),
        )
        .where(
            or_(
                AlbumRecord.owner_id == user_id,
                AlbumMemberRecord.user_id.is_not(None),
            )
        )
    )


def _to_access(row: Row[AlbumRecord, MemberRole], user_id: uuid.UUID) -> AlbumAccess:
    record, member_role = row
    role = (
        AlbumRole.OWNER
        if record.owner_id == user_id
        else AlbumRole(MemberRole(member_role).value)
    )
    return AlbumAccess(_to_entity(record), role)


def _copy(album: Album, record: AlbumRecord) -> None:
    record.name = album.name
    record.base_category = album.category.base
    record.custom_category = album.category.custom
    record.description = album.description
    record.date_start = album.dates.start
    record.date_end = album.dates.end
    record.order_version = album.order_version
    record.text_order_version = album.text_order_version


def _to_entity(record: AlbumRecord) -> Album:
    return Album(
        id=record.id,
        owner_id=record.owner_id,
        name=record.name,
        category=Category(base=record.base_category, custom=record.custom_category),
        description=record.description,
        dates=AlbumDates(record.date_start, record.date_end),
        created_at=record.created_at,
        updated_at=record.updated_at,
        cover=_cover(record),
        order_version=record.order_version,
        text_order_version=record.text_order_version,
    )


def _cover(record: AlbumRecord) -> AlbumCover | None:
    if record.cover_photo_id is None and record.cover_upload_key is None:
        return None
    return AlbumCover(record.cover_photo_id, record.cover_upload_key)

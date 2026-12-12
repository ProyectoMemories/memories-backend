"""MemberGateway y PeopleDirectory con SQLAlchemy (A3).

Leen app_user con PersonRecord, un modelo propio de solo lectura: albums no
importa auth ni users (CLAUDE.md §7).
"""

import uuid

from sqlalchemy import Row, Select, delete, exists, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.modules.albums.adapters.gateways.orm_models import (
    AlbumMemberRecord,
    MemberRole,
    PersonRecord,
)
from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.use_cases.member_ports import AlbumMember, Person


class SqlMemberGateway:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_of(self, album_id: uuid.UUID) -> list[AlbumMember]:
        query = _members().where(AlbumMemberRecord.album_id == album_id)
        query = query.order_by(
            func.lower(PersonRecord.first_name),
            func.lower(PersonRecord.paternal_surname),
            PersonRecord.username,
        )
        return [_to_member(row) for row in self._session.execute(query)]

    def get(self, album_id: uuid.UUID, user_id: uuid.UUID) -> AlbumMember | None:
        query = _members().where(
            AlbumMemberRecord.album_id == album_id,
            AlbumMemberRecord.user_id == user_id,
        )
        row = self._session.execute(query).one_or_none()
        return _to_member(row) if row else None

    def set_role(
        self, album_id: uuid.UUID, user_id: uuid.UUID, role: AlbumRole
    ) -> None:
        self._session.execute(
            update(AlbumMemberRecord)
            .where(
                AlbumMemberRecord.album_id == album_id,
                AlbumMemberRecord.user_id == user_id,
            )
            .values(role=MemberRole(role.value))
            .execution_options(synchronize_session=False)
        )

    def remove(self, album_id: uuid.UUID, user_id: uuid.UUID) -> None:
        self._session.execute(
            delete(AlbumMemberRecord)
            .where(
                AlbumMemberRecord.album_id == album_id,
                AlbumMemberRecord.user_id == user_id,
            )
            .execution_options(synchronize_session=False)
        )

    def count(self, album_id: uuid.UUID) -> int:
        query = select(func.count()).where(AlbumMemberRecord.album_id == album_id)
        return self._session.scalar(query) or 0

    def has_email(self, album_id: uuid.UUID, email: str) -> bool:
        # lower(email) usa uq_app_user_email_ci.
        condition = (
            (AlbumMemberRecord.album_id == album_id)
            & (AlbumMemberRecord.user_id == PersonRecord.id)
            & (func.lower(PersonRecord.email) == email.lower())
        )
        return bool(self._session.scalar(select(exists().where(condition))))

    def add(self, album_id: uuid.UUID, user_id: uuid.UUID, role: AlbumRole) -> None:
        # Si ya era miembro, no cambia su rol (HU-12).
        self._session.execute(
            insert(AlbumMemberRecord)
            .values(album_id=album_id, user_id=user_id, role=MemberRole(role.value))
            .on_conflict_do_nothing()
        )


def _members() -> Select[uuid.UUID, str, str, str, MemberRole]:
    """Miembros con su nombre; nunca el correo (RN-78)."""
    return select(
        AlbumMemberRecord.user_id,
        PersonRecord.first_name,
        PersonRecord.paternal_surname,
        PersonRecord.username,
        AlbumMemberRecord.role,
    ).join(PersonRecord, PersonRecord.id == AlbumMemberRecord.user_id)


def _to_member(row: Row[uuid.UUID, str, str, str, MemberRole]) -> AlbumMember:
    user_id, first_name, paternal_surname, username, role = row
    return AlbumMember(
        user_id,
        first_name,
        paternal_surname,
        username,
        AlbumRole(MemberRole(role).value),
    )


class SqlPeopleDirectory:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, user_id: uuid.UUID) -> Person | None:
        record = self._session.get(PersonRecord, user_id)
        if record is None:
            return None
        return Person(
            id=record.id,
            first_name=record.first_name,
            paternal_surname=record.paternal_surname,
            username=record.username,
            email=record.email,
        )

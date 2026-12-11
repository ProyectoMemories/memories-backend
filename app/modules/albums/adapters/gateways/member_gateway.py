"""MemberGateway y PeopleDirectory con SQLAlchemy (A3).

Leen app_user con PersonRecord, un modelo propio de solo lectura: albums no
importa auth ni users (CLAUDE.md §7).
"""

import uuid

from sqlalchemy import exists, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.modules.albums.adapters.gateways.orm_models import (
    AlbumMemberRecord,
    MemberRole,
    PersonRecord,
)
from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.use_cases.member_ports import Person


class SqlMemberGateway:
    def __init__(self, session: Session) -> None:
        self._session = session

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

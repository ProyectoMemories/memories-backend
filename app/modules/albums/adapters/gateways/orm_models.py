"""Modelos ORM de album, album_member, tag y album_tag (migración 0001).

Solo mapean las columnas que usan A1 y A2; la portada (A4) y el último aviso anual
(RF-14) se agregan cuando haga falta. Las tablas las crea la migración.
"""

import uuid
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import Enum, FetchedValue
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.albums.entities.album import AlbumRole, BaseCategory
from app.shared.adapters.orm_base import Base


class MemberRole(StrEnum):
    """Enum member_role de la base: el dueño no está en album_member (RN-03)."""

    EDITOR = AlbumRole.EDITOR.value
    VIEWER = AlbumRole.VIEWER.value


def _pg_enum(enum: type[StrEnum], name: str) -> Enum:
    # El tipo ya lo crea la migración; aquí solo se usa.
    return Enum(
        enum,
        name=name,
        create_type=False,
        values_callable=lambda members: [member.value for member in members],
    )


class AlbumRecord(Base):
    __tablename__ = "album"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    owner_id: Mapped[uuid.UUID]
    name: Mapped[str]
    base_category: Mapped[BaseCategory | None] = mapped_column(
        _pg_enum(BaseCategory, "base_category")
    )
    custom_category: Mapped[str | None]
    description: Mapped[str | None]
    date_start: Mapped[date | None]
    date_end: Mapped[date | None]
    created_at: Mapped[datetime]
    # Lo cambia el trigger trg_album_updated_at.
    updated_at: Mapped[datetime] = mapped_column(server_onupdate=FetchedValue())


class AlbumMemberRecord(Base):
    __tablename__ = "album_member"

    album_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    role: Mapped[MemberRole] = mapped_column(_pg_enum(MemberRole, "member_role"))


class TagRecord(Base):
    __tablename__ = "tag"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    # Siempre en minúsculas (ck_tag_name_lowercase, RN-73).
    name: Mapped[str]


class AlbumTagRecord(Base):
    __tablename__ = "album_tag"

    album_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    tag_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    added_by: Mapped[uuid.UUID | None]
